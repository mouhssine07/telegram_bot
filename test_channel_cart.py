"""Offline checks for choosing products inside the channel."""
import contextlib
import io

from test_bot import BotTestCase


class ChannelCartTests(BotTestCase):
    def setUp(self):
        super().setUp()
        self.bot.CHANNEL_ID = "@channel"
        self.products["p0002"] = {"sku": "p0002", "name": "Second watch", "price_dh": 80}
        self.bot.save_products(self.products)

    def tap(self, data, user=101):
        self.bot.handle_callback({"id": "tap", "data": data, "from": {"id": user},
                                  "message": {"message_id": 50, "chat": {"id": -1001, "type": "channel"}}},
                                 self.products, self.db)
        return self.calls[-1][1].get("text", "")

    def cart(self, user=101):
        return {row["sku"]: row["quantity"] for row in self.bot.basket_rows(self.db, user)}

    def test_plus_and_minus_stay_in_channel_and_are_private_to_each_customer(self):
        self.assertIn("Test watch: 1", self.tap("c:1:p0001"))
        self.assertIn("Test watch: 2", self.tap("c:1:p0001"))
        self.tap("c:5:p0002")
        self.assertIn("Test watch: 1", self.tap("c:-1:p0001"))
        self.tap("c:1:p0001", user=202)
        self.assertEqual(self.cart(), {"p0001": 1, "p0002": 5})
        self.assertEqual(self.cart(202), {"p0001": 1})
        self.tap("c:-1:p0001")
        self.assertEqual(self.cart(), {"p0002": 5})
        self.tap("c:-1:p0001")
        self.assertEqual(self.cart(), {"p0002": 5})
        self.assertEqual({method for method, _ in self.calls}, {"answerCallbackQuery"})

    def test_limits_for_stock_total_and_removed_products(self):
        self.bot.shop.set_stock(self.db, "p0001", 3)
        self.assertIn("3", self.tap("c:5:p0001"))
        self.bot.shop.set_stock(self.db, "p0002", 0)
        self.tap("c:1:p0002")
        self.tap("c:1:p0009")
        self.tap("c:100:p0001")
        self.assertEqual(self.cart(), {})
        self.db.execute("INSERT INTO basket_items VALUES (101, 'p0009', 999, 'channel')")
        self.db.commit()
        self.tap("c:5:p0001")
        self.tap("c:1:p0001")
        self.assertEqual(self.cart(), {"p0001": 1, "p0009": 999})
        self.tap("c:-1:p0009")
        self.assertEqual(self.cart()["p0009"], 998)

    def test_popups_fit_telegram_limit_with_large_cart(self):
        self.assertIn("خاوية", self.tap("c:show"))
        for number in range(10, 30):
            sku = f"p{number:04d}"
            self.products[sku] = {"sku": sku, "name": "ساعة ⌚ " * 12, "price_dh": 999}
        self.bot.save_products(self.products)
        for number in range(10, 30):
            text = self.tap(f"c:5:p{number:04d}")
            self.assertLessEqual(len(text.encode("utf-16-le")) // 2, 200)
        text = self.tap("c:show")
        self.assertLessEqual(len(text.encode("utf-16-le")) // 2, 200)
        self.assertIn("100 قطعة — 99900 DH", text)
        self.assertEqual(self.calls[-1][1]["show_alert"], "true")
        self.tap("c:1:p0001")
        self.assertEqual(len(self.cart()), 20)

    def test_expired_tap_is_not_counted_but_uncertain_connection_is(self):
        for error, expected in ((self.bot.shop.TelegramError("Bad Request: query is too old", 400), {}),
                                (RuntimeError("timed out"), {"p0001": 1})):
            def failing(method, data=None, timeout=15):
                self.calls.append((method, dict(data or {})))
                raise error
            self.bot.api = failing
            with contextlib.redirect_stderr(io.StringIO()):
                self.tap("c:1:p0001")
            self.assertEqual(self.cart(), expected)

    def test_order_button_opens_filled_cart_and_completes_order(self):
        self.text(101, "/start o_p0001_channel")
        self.assertIn("order:p0001:channel", self.calls[-1][1]["reply_markup"])
        self.tap("c:5:p0001")
        self.tap("c:5:p0002")
        for payload in ("o_p0002_channel", "cart"):
            self.text(101, "/start " + payload)
            self.assertIn("basket:checkout", self.calls[-1][1]["reply_markup"])
        self.callback(101, "basket:checkout", self.next_id)
        for value in ["Customer X", "0612345678", "Rabat", "Test street"]:
            self.text(101, value)
        self.callback(101, "note:done", self.next_id)
        self.callback(101, "confirm", self.next_id)
        order = self.db.execute("SELECT * FROM orders").fetchone()
        self.assertEqual((order["quantity"], order["total_dh"], order["source"]), (10, 1000, "channel"))
        self.assertEqual(self.cart(), {})

    def test_channel_tap_during_review_requires_new_confirmation(self):
        self.tap("c:5:p0001")
        self.tap("c:5:p0002")
        self.callback(101, "basket:checkout", 1)
        for value in ["Customer X", "0612345678", "Rabat", "Test street"]:
            self.text(101, value)
        self.callback(101, "note:done", self.next_id)
        review = self.next_id
        self.tap("c:1:p0001")
        self.callback(101, "confirm", review)
        self.assertEqual(self.db.execute("SELECT count(*) FROM orders").fetchone()[0], 0)
        self.callback(101, "confirm", self.next_id)
        self.assertEqual(self.db.execute("SELECT quantity FROM orders").fetchone()[0], 11)

    def test_pinned_message_is_reused_and_recreated_if_deleted(self):
        self.text(101, "/pin-pannel")
        self.assertFalse(any(method == "pinChatMessage" for method, _ in self.calls))
        self.text(999, "/pin-pannel")
        self.text(999, "/pin_panel")
        def posts():
            return sum(method == "sendMessage" and data["chat_id"] == "@channel" for method, data in self.calls)
        self.assertEqual(posts(), 1)
        self.assertEqual(sum(method == "pinChatMessage" for method, _ in self.calls), 2)
        def deleted(method, data=None, timeout=15):
            if method == "editMessageText":
                raise self.bot.shop.TelegramError("Bad Request: message to edit not found", 400)
            return self.api(method, data, timeout)
        self.bot.api = deleted
        self.text(999, "/pin-pannel")
        self.assertEqual(posts(), 2)

    def test_linked_album_photo_falls_back_to_caption_link(self):
        for number, (mid, response) in enumerate(((74, "refused"), (75, "ignored"), (76, "accepted"))):
            sku = f"p001{number}"
            self.products[sku] = {"sku": sku, "name": "Watch", "price_dh": 80}
            self.db.execute("INSERT INTO channel_products VALUES ('-1001', ?, ?, '@channel', 'photo', NULL, 'f', NULL, '{}', 1)", (mid, sku))
            self.db.commit()
            self.bot.save_products(self.products)
            def telegram(method, data=None, timeout=15):
                self.api(method, data, timeout)
                if method == "editMessageCaption":
                    if "reply_markup" in data and response == "refused":
                        raise self.bot.shop.TelegramError("Bad Request: message can't be edited", 400)
                    return {"message_id": mid, **({"reply_markup": {}, "media_group_id": "g"} if response == "ignored"
                                                  else {"reply_markup": {"inline_keyboard": [[]]}})}
                return {"message_id": 1}
            self.bot.api = telegram
            self.calls.clear()
            self.text(999, "/edit " + sku)
            edits = [data for method, data in self.calls if method == "editMessageCaption"]
            is_album = response != "accepted"
            self.assertEqual("زيد للسلة" in edits[-1]["caption"], is_album)
            self.assertEqual("reply_markup" in edits[-1], not is_album)
            self.calls.clear()
            self.text(999, "/edit " + sku)
            self.assertEqual(sum(method == "editMessageCaption" for method, _ in self.calls), 1)
