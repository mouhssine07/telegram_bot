"""Run once with the bot stopped: remove cart buttons and links from recorded channel posts.

    python clean_channel.py

Only posts recorded in the database are edited; they keep their place, photos and message IDs.
The pinned cart message is deleted. Running it again is safe.
"""

import sys
import time

import shop_updates as shop

PAUSE = 3  # Seconds between edits, to stay within Telegram's limits.


def patient_api(bot, sleep):
    """Pace edits and wait out rate limits and short connection problems."""
    original = bot.api

    def call(method, data=None, timeout=15):
        for attempt in range(1, 7):
            try:
                if method.startswith("editMessage"):
                    sleep(PAUSE)
                return original(method, data, timeout)
            except RuntimeError as exc:
                code = getattr(exc, "code", 0)
                temporary = not isinstance(exc, shop.TelegramError) or code == 429 or code >= 500
                if not temporary or attempt == 6:
                    raise
                sleep(max(getattr(exc, "retry_after", 0), 5 * attempt))
    return call


def remove_pinned_message(bot, db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='channel_cart_posts'").fetchone():
        return
    for row in db.execute("SELECT * FROM channel_cart_posts").fetchall():
        try:
            bot.api("deleteMessage", {"chat_id": row["target_chat_id"], "message_id": row["message_id"]})
        except shop.TelegramError as exc:
            if "message to delete not found" not in str(exc).lower():
                print(f"Pinned cart message not deleted, remove it by hand in the channel: {exc}")
                continue
        with db:
            db.execute("DELETE FROM channel_cart_posts WHERE target_chat_id=?", (row["target_chat_id"],))
        print("Pinned cart message deleted.")


def clean(bot, db, products, username, sleep=time.sleep):
    """Reapply the normal layout to every recorded post. Returns the products with a problem."""
    paced = patient_api(bot, sleep)
    counts = {}

    def counting(method, data=None, timeout=15):
        if not method.startswith("editMessage"):
            return paced(method, data, timeout)
        try:
            result = paced(method, data, timeout)
        except RuntimeError as exc:
            if "message is not modified" not in str(exc).lower():
                counts["failed"].append(str(exc))
                raise
            counts["done"] += 1
            raise
        counts["done"] += 1
        return result

    bot.api = counting
    bot.send = lambda chat_id, text, rows=None: {"message_id": 0}  # Report here, not in Telegram.
    remove_pinned_message(bot, db)
    problems = []
    for number, sku in enumerate(products, 1):
        counts.update(done=0, failed=[])
        bot.edit_published_product(int(bot.ADMIN_CHAT_ID), f"/edit {sku}", products, db, username)
        if counts["failed"]:
            problems.append(sku)
        print(f"[{number}/{len(products)}] {sku}: {counts['done']} cleaned"
              + (f", {len(counts['failed'])} failed ({counts['failed'][0]})" if counts["failed"] else ""), flush=True)
    return problems


def main():
    import bot
    if not (bot.TOKEN and bot.ADMIN_CHAT_ID and bot.CHANNEL_ID):
        sys.exit("BOT_TOKEN, ADMIN_CHAT_ID and CHANNEL_ID must be set in .env.")
    problems = clean(bot, bot.connect(), bot.load_products(), bot.api("getMe")["username"])
    print("\nFinished." + (f" Check these products in the channel: {', '.join(problems)}" if problems else " No problems."))


if __name__ == "__main__":
    main()
