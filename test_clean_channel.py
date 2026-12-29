"""Offline checks for the one-time channel cleanup."""
import contextlib
import io

import clean_channel
from test_bot import BotTestCase


class CleanChannelTests(BotTestCase):
    def setUp(self):
        super().setUp()
        self.bot.CHANNEL_ID = "@channel"
        for sku in ("p0002", "p0003", "p0004"):
            self.products[sku] = {"sku": sku, "name": "Watch " + sku, "price_dh": 80}
        self.bot.save_products(self.products)
        with self.db:
            self.db.execute("INSERT INTO published_posts VALUES (999, 5, 'p0001', '@channel', 71)")
            self.db.execute("INSERT INTO published_albums VALUES (999, 'g', 'p0002', '@channel', '[72, 73]', NULL)")
            self.db.execute("""INSERT INTO channel_products VALUES
                ('-1001', 74, 'p0003', '@channel', 'photo', NULL, NULL, NULL, '{}', 1)""")
            self.db.execute("CREATE TABLE channel_cart_posts (target_chat_id TEXT PRIMARY KEY, message_id INTEGER)")
            self.db.execute("INSERT INTO channel_cart_posts VALUES ('@channel', 90)")
        self.errors = {}
        self.sleeps = []
        self.bot.api = self.flaky_api

    def flaky_api(self, method, data=None, timeout=15):
        errors = self.errors.get((data or {}).get("message_id"))
        if errors:
            raise errors.pop(0)
        return self.api(method, data, timeout)

    def clean(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return clean_channel.clean(self.bot, self.db, self.products, "TestBot", sleep=self.sleeps.append)

    def test_buttons_links_and_pinned_message_are_removed(self):
        self.assertEqual(self.clean(), [])
        edits = {data["message_id"]: data for method, data in self.calls if method.startswith("editMessage")}
        self.assertEqual(set(edits), {71, 72, 74})
        for message_id in (71, 74):
            self.assertEqual(edits[message_id]["reply_markup"], '{"inline_keyboard": []}')
        for data in edits.values():
            self.assertNotIn("زيد للسلة", data["caption"])
            self.assertIn("طلب دابا", data["caption"])
        self.assertEqual([data["message_id"] for method, data in self.calls if method == "deleteMessage"], [90])
        self.assertEqual(self.db.execute("SELECT count(*) FROM channel_cart_posts").fetchone()[0], 0)
        self.assertEqual({method for method, _ in self.calls}, {"editMessageCaption", "deleteMessage"})

    def test_rate_limit_is_waited_out_and_missing_post_is_reported(self):
        self.errors[71] = [self.bot.shop.TelegramError("Too Many Requests", 429, 40)]
        self.errors[72] = [self.bot.shop.TelegramError("Bad Request: message to edit not found", 400)]
        self.errors[74] = [self.bot.shop.TelegramError("Bad Request: message is not modified", 400)]
        self.assertEqual(self.clean(), ["p0002"])
        self.assertIn(40, self.sleeps)
        self.assertIn(71, [data.get("message_id") for _, data in self.calls])
