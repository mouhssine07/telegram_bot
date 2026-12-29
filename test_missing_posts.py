"""Offline checks for finding channel posts whose recorded message is gone."""
from test_bot import BotTestCase


class MissingPostTests(BotTestCase):
    def setUp(self):
        super().setUp()
        self.bot.CHANNEL_ID = "@channel"
        self.products["p0072"] = {"sku": "p0072", "name": "Gold watch", "price_dh": 150,
                                  "description": "Gold watch\nSteel\n150 DH"}
        self.bot.save_products(self.products)
        with self.db:
            self.db.execute("INSERT INTO published_posts VALUES (999, 5, 'p0001', '@channel', 70)")
            self.db.execute("INSERT INTO published_posts VALUES (999, 6, 'p0072', '@channel', 500)")
        self.gone = {500}
        self.bot.api = self.telegram

    def telegram(self, method, data=None, timeout=15):
        if method.startswith("editMessage") and data["message_id"] in self.gone:
            raise self.bot.shop.TelegramError("Bad Request: message to edit not found", 400)
        result = self.api(method, data, timeout)
        if method == "getChat":
            return {"id": -1001234, "username": "channel", "type": "channel"}
        if method == "getMe":
            return {"id": 777}
        if method == "getChatMember":
            return {"status": "administrator", "can_edit_messages": True}
        if method == "forwardMessage":
            return {"message_id": 1, "photo": [{"file_id": "f"}], "caption": "Different text\n150 DH"}
        return result

    def update_all(self):
        self.calls.clear()
        self.text(999, "/update-pannel")
        now = self.bot.time.time()
        for tick in range(20):
            self.bot.process_post_updates(self.db, self.products, "TestBot", now=now + tick * 100)

    def edited(self):
        return [data["message_id"] for method, data in self.calls if method.startswith("editMessage")]

    def lost(self):
        return [row[0] for row in self.db.execute("SELECT sku FROM missing_posts ORDER BY sku")]

    def forward(self, caption, message_id=812, entities=None, **extra):
        self.bot.handle_text({"chat": {"id": 999, "type": "private"}, "message_id": 40, "caption": caption,
                              "caption_entities": entities or [], "photo": [{"file_id": "fwd"}],
                              "forward_origin": {"type": "channel", "message_id": message_id,
                                                 "chat": {"id": -1001234, "username": "channel"}}, **extra},
                             self.products, self.db, "TestBot")

    def test_original_channel_post_is_found_automatically_and_remembered(self):
        with self.db:
            self.db.execute("INSERT INTO product_imports VALUES ('channel:-1001234:812', 'p0072')")
        self.update_all()
        self.assertEqual(self.edited(), [70, 812])
        self.assertEqual(self.lost(), [])
        self.assertNotIn("🔎", self.sent_text())
        self.update_all()
        self.assertCountEqual(self.edited(), [70, 812])

    def test_every_lost_product_is_listed_by_name(self):
        for number in range(100, 145):
            sku = f"p0{number}"
            self.products[sku] = {"sku": sku, "name": f"Watch {number}", "price_dh": 10}
            self.db.execute("INSERT INTO published_posts VALUES (999, ?, ?, '@channel', 500)", (number, sku))
        self.db.commit()
        self.bot.save_products(self.products)
        self.text(999, "/update-pannel")
        now = self.bot.time.time()
        for tick in range(60):
            self.bot.process_post_updates(self.db, self.products, "TestBot", now=now + tick * 100)
        for sku in ("p0072 — Gold watch", "p0100 — Watch 100", "p0144 — Watch 144"):
            self.assertIn(sku, self.sent_text())
        self.assertEqual(len(self.lost()), 46)

    def test_deleted_album_button_message_is_not_a_problem(self):
        with self.db:
            self.db.execute("DELETE FROM published_posts WHERE sku='p0072'")
            self.db.execute("INSERT INTO published_albums VALUES (999, 'g', 'p0072', '@channel', '[80,81]', 500)")
        self.update_all()
        self.assertEqual(self.lost(), [])
        self.assertIn("2 منتج بلا مشاكل", self.sent_text())

    def test_forwarded_manual_post_is_relinked_without_new_product(self):
        self.update_all()
        self.assertEqual(self.lost(), ["p0072"])
        self.calls.clear()
        self.forward("Gold watch\nSteel\n150 DH")
        self.assertEqual(self.edited(), [812])
        self.assertEqual(set(self.products), {"p0001", "p0072"})
        self.update_all()
        self.assertCountEqual(self.edited(), [70, 812])
        self.assertEqual(self.lost(), [])

    def test_forwarded_bot_post_is_recognised_by_its_order_link(self):
        for link in ("p_p0072_channel", "o_p0072_channel", "a_p0072_channel"):
            entity = [{"type": "text_link", "offset": 0, "length": 1, "url": "https://t.me/TestBot?start=" + link}]
            self.assertEqual(self.bot.identify_post({"caption": "x", "caption_entities": entity}, self.products, self.db), "p0072")
        self.forward("LUXEVISTA\nOld name\n99 DH", entities=entity, media_group_id="g1")
        edit = next(data for method, data in self.calls if method == "editMessageCaption")
        self.assertIn("Gold watch", edit["caption"])
        self.assertNotIn("reply_markup", edit)
        self.assertEqual(set(self.products), {"p0001", "p0072"})

    def test_same_name_and_price_asks_for_the_code(self):
        self.products["p0073"] = {**self.products["p0072"], "sku": "p0073"}
        self.bot.save_products(self.products)
        with self.db:
            self.db.executemany("INSERT INTO missing_posts VALUES (?)", [("p0072",), ("p0073",)])
        self.forward("Gold watch\nSteel\n150 DH")
        self.assertEqual(self.edited(), [])
        self.assertIn("p0072, p0073", self.sent_text())
        self.assertEqual(len(self.products), 3)

    def test_edit_with_code_and_link_relinks_lost_product_with_other_text(self):
        self.update_all()
        self.text(999, "/edit p0072 https://t.me/channel/812")
        row = self.db.execute("SELECT sku, message_id FROM channel_products").fetchone()
        self.assertEqual(tuple(row), ("p0072", 812))
        self.assertEqual(self.lost(), [])
        self.assertEqual(set(self.products), {"p0001", "p0072"})

    def test_target_command_relinks_or_imports_each_link_with_buttons(self):
        self.update_all()
        captions = {812: "Gold watch\nSteel\n150 DH", 813: "Silver watch\n90 DH"}
        def telegram(method, data=None, timeout=15):
            result = self.telegram(method, data, timeout)
            if method == "forwardMessage":
                return {"message_id": 1, "photo": [{"file_id": "f"}], "caption": captions[data["message_id"]]}
            return result
        self.bot.api = telegram
        self.calls.clear()
        self.text(999, "/update-pannel-target https://t.me/channel/812 t.me/channel/813")
        self.assertEqual(self.edited(), [812, 813])
        edits = [data for method, data in self.calls if method == "editMessageCaption"]
        for data, sku in zip(edits, ("p0072", "p0002")):
            for button in ("c:-1:", "c:1:", "c:5:"):
                self.assertIn(button + sku, data["reply_markup"])
        self.assertEqual(set(self.products), {"p0001", "p0002", "p0072"})
        self.assertEqual(self.lost(), [])
        self.text(999, "/update_panel_target https://t.me/channel/813")
        self.assertEqual(len(self.products), 3)

    def test_target_command_accepts_code_and_explains_albums(self):
        self.update_all()
        def telegram(method, data=None, timeout=15):
            result = self.telegram(method, data, timeout)
            return {**result, "media_group_id": "g"} if method == "forwardMessage" else result
        self.bot.api = telegram
        self.text(999, "/update-pannel-target p0072 https://t.me/channel/812")
        self.assertEqual(self.db.execute("SELECT sku FROM channel_products").fetchone()[0], "p0072")
        self.assertIn("هادا ألبوم", self.calls[-1][1]["text"])

    def test_target_command_rejects_customers_and_bad_arguments(self):
        self.text(101, "/update-pannel-target https://t.me/channel/812")
        for arguments in ("", " p0072", " p0072 p0001", " https://t.me/other/812",
                          "".join(f" https://t.me/channel/{number}" for number in range(1, 12))):
            self.text(999, "/update-pannel-target" + arguments)
        self.assertEqual(self.edited(), [])
        self.assertEqual(self.db.execute("SELECT count(*) FROM channel_products").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM post_update_jobs").fetchone()[0], 0)

    def test_failed_relink_changes_nothing(self):
        self.update_all()
        self.gone.add(812)
        self.forward("Gold watch\nSteel\n150 DH")
        self.assertEqual(self.db.execute("SELECT count(*) FROM channel_products").fetchone()[0], 0)
        self.assertEqual(self.lost(), ["p0072"])

    def test_new_forwarded_product_is_still_imported(self):
        self.forward("Silver watch\n90 DH")
        self.assertEqual(self.products["p0002"]["name"], "Silver watch")
        self.assertEqual(self.edited(), [])

    def test_customer_sees_original_photo_when_channel_copy_is_gone(self):
        with self.db:
            self.db.execute("INSERT INTO source_imports VALUES (999, 6, 'p0072')")
        def copy(method, data=None, timeout=15):
            if method == "copyMessage" and data["message_id"] == 500:
                raise self.bot.shop.TelegramError("Bad Request: message to copy not found", 400)
            return self.api(method, data, timeout)
        self.bot.api = copy
        self.text(101, "/start p_p0072_channel")
        self.assertTrue(any(method == "copyMessage" and data["message_id"] == 6 for method, data in self.calls))
        self.assertNotIn("ما قدرناش", self.sent_text())
