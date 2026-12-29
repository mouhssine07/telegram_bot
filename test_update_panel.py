"""Offline checks for the bulk channel update and add-to-cart links."""
from test_bot import BotTestCase


class UpdatePanelTests(BotTestCase):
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
                ('-1001', 74, 'p0003', '@channel', 'text', NULL, NULL, NULL, '{}', 1)""")
        self.errors = {}
        self.bot.api = self.flaky_api

    def flaky_api(self, method, data=None, timeout=15):
        errors = self.errors.get((data or {}).get("message_id"))
        if errors:
            self.calls.append(("failed", dict(data)))
            raise errors.pop(0)
        return self.api(method, data, timeout)

    def run_queue(self, ticks=40, step=100):
        now = self.bot.time.time()
        for tick in range(ticks):
            self.bot.process_post_updates(self.db, self.products, "TestBot", now=now + tick * step)

    def edited(self):
        return [data["message_id"] for method, data in self.calls if method.startswith("editMessage")]

    def reports(self):
        return [data["text"] for method, data in self.calls if method == "sendMessage" and data["chat_id"] == 999]

    def test_updates_every_recorded_post_once_with_cart_link(self):
        self.text(999, "/update-pannel")
        self.assertEqual(self.edited(), [])
        self.assertIn("p0004", self.reports()[0])
        self.run_queue()
        self.assertEqual(self.edited(), [71, 72, 74])
        for method, data in self.calls:
            if method.startswith("editMessage"):
                is_album = data["message_id"] == 72
                links = data.get("caption_entities") or data["entities"]
                self.assertEqual("start=a_p000" in links, is_album)
                self.assertEqual("c:1:p000" in data.get("reply_markup", ""), not is_album)
        self.assertEqual(len(self.reports()), 2)
        self.assertIn("3 منشور", self.reports()[1])
        self.assertFalse(any(method in ("sendPhoto", "copyMessage", "deleteMessage") for method, _ in self.calls))

    def test_command_spellings_and_admin_only(self):
        self.text(101, "/update-pannel")
        self.assertEqual(self.db.execute("SELECT count(*) FROM post_update_jobs").fetchone()[0], 0)
        for command in ("/update-pannel", "/update_panel", "/Update-Panel"):
            self.db.execute("DELETE FROM post_update_jobs")
            self.text(999, command)
            self.assertEqual(self.db.execute("SELECT count(*) FROM post_update_jobs").fetchone()[0], 3)

    def test_products_are_spaced_and_repeat_command_does_not_restart(self):
        self.text(999, "/update-pannel")
        now = self.bot.time.time()
        for _ in range(5):
            self.bot.process_post_updates(self.db, self.products, "TestBot", now=now)
        self.assertEqual(self.edited(), [71])
        self.text(999, "/update-pannel")
        self.assertIn("باقي 2", self.reports()[-1])

    def test_rate_limit_waits_then_finishes_after_restart(self):
        self.errors[71] = [self.bot.shop.TelegramError("Too Many Requests", 429, 50)]
        self.text(999, "/update-pannel")
        now = self.bot.time.time()
        self.bot.process_post_updates(self.db, self.products, "TestBot", now=now)
        self.bot.process_post_updates(self.db, self.products, "TestBot", now=now + 40)
        self.assertEqual(self.edited(), [])
        self.db.close()
        self.db = self.bot.connect()
        self.run_queue()
        self.assertCountEqual(self.edited(), [71, 72, 74])

    def test_missing_post_is_reported_and_others_continue(self):
        self.errors[72] = [self.bot.shop.TelegramError("Bad Request: message to edit not found", 400)]
        self.text(999, "/update-pannel")
        self.run_queue()
        self.assertEqual(self.edited(), [71, 74])
        self.assertIn("p0002", self.reports()[-1])

    def test_unchanged_post_is_not_a_failure(self):
        self.errors[71] = [self.bot.shop.TelegramError("Bad Request: message is not modified", 400)]
        self.text(999, "/update-pannel")
        self.run_queue()
        self.assertNotIn("⚠️", self.reports()[-1])

    def test_lost_connection_gives_up_after_limited_attempts(self):
        self.errors[71] = [RuntimeError("offline") for _ in range(50)]
        self.text(999, "/update-pannel")
        self.run_queue()
        self.assertEqual(sum(method == "failed" for method, _ in self.calls), 6)
        self.assertEqual(self.edited(), [72, 74])
        self.assertIn("p0001", self.reports()[-1])

    def test_channel_cart_link_asks_quantity_and_opens_cart(self):
        self.text(101, "/start a_p0001_channel")
        self.assertTrue(any(method == "copyMessage" for method, _ in self.calls))
        self.assertEqual(self.bot.session(self.db, 101)[0], "basket_quantity")
        self.text(101, "4")
        self.assertEqual([(row["sku"], row["quantity"], row["source"]) for row in self.bot.basket_rows(self.db, 101)],
                         [("p0001", 4, "channel")])
        self.text(101, "/start a_missing_channel")
        self.assertIsNone(self.bot.session(self.db, 101))
