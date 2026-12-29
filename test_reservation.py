"""Offline checks for stock reserved by orders and returned before shipping."""
from test_bot import BotTestCase


class ReservationTests(BotTestCase):
    def stock(self, sku="p0001"):
        return self.bot.shop.stock(self.db, sku)

    def order(self, quantity=25, chat_id=101):
        self.text(999, f"/stock p0001 {quantity}")
        self.callback(chat_id, "confirm", self.fill_form(chat_id))

    def status(self, status, order_id=1):
        order = self.db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        self.callback(999, f"adm:s:{order['admin_key']}:{order['status_version']}:{status}", 50)
        return self.db.execute("SELECT status FROM orders WHERE id=?", (order_id,)).fetchone()[0]

    def test_second_customer_cannot_take_the_same_last_pieces(self):
        self.text(999, "/stock p0001 10")
        first = self.fill_form(101)
        second = self.fill_form(202)
        self.callback(101, "confirm", first)
        self.callback(202, "confirm", second)
        self.assertEqual([row[0] for row in self.db.execute("SELECT chat_id FROM orders")], [101])
        self.assertEqual(self.stock(), 0)

    def test_repeated_confirmation_reserves_once(self):
        self.text(999, "/stock p0001 25")
        message_id = self.fill_form()
        self.callback(101, "confirm", message_id)
        self.callback(101, "confirm", message_id)
        self.assertEqual(self.stock(), 15)

    def test_cancel_returns_once_and_reopen_reserves_again(self):
        self.order()
        self.status("confirmed")
        self.assertEqual(self.stock(), 15)
        self.status("cancelled")
        self.assertEqual(self.stock(), 25)
        self.status("new")
        self.assertEqual(self.stock(), 15)
        self.status("cancelled")
        self.text(999, "/delete 1")
        self.assertEqual(self.stock(), 25)

    def test_reopen_is_refused_when_pieces_were_sold(self):
        self.order(10)
        self.status("cancelled")
        self.text(999, "/stock p0001 9")
        self.assertEqual(self.status("confirmed"), "cancelled")
        self.assertEqual(self.stock(), 9)
        self.assertEqual(self.db.execute("SELECT count(*) FROM order_status_history").fetchone()[0], 1)
        self.assertFalse(any("تأكد الطلب ديالك" in data.get("text", "") for method, data in self.calls))

    def test_shipped_pieces_are_not_returned(self):
        self.order()
        self.status("shipped")
        self.status("cancelled")
        self.assertEqual(self.stock(), 15)
        self.status("delivered")
        self.assertEqual(self.stock(), 15)
        self.text(999, "/delete 1")
        self.assertEqual(self.stock(), 15)

    def test_returned_pieces_queue_restock_alert(self):
        self.order(10)
        self.callback(202, "restock:p0001", 99)
        self.status("cancelled")
        self.assertEqual([row[0] for row in self.db.execute(
            "SELECT chat_id FROM notification_jobs WHERE kind='restock' AND status='pending'")], [202])

    def test_leftover_below_minimum_is_sold_out_and_alerts_at_ten(self):
        self.order(15)
        self.assertEqual(self.stock(), 5)
        self.calls.clear()
        self.text(202, "/start p_p0001_channel")
        self.assertIn("restock:p0001", self.calls[-1][1]["reply_markup"])
        self.assertNotIn("order:p0001", self.calls[-1][1]["reply_markup"])
        self.callback(202, "restock:p0001", 99)
        jobs = "SELECT count(*) FROM notification_jobs WHERE kind='restock' AND status='pending'"
        self.text(999, "/stock p0001 9")
        self.assertEqual(self.db.execute(jobs).fetchone()[0], 0)
        self.text(999, "/stock p0001 10")
        self.assertEqual(self.db.execute(jobs).fetchone()[0], 1)

    def test_alert_waits_if_stock_drops_below_minimum_before_delivery(self):
        self.text(999, "/stock p0001 0")
        self.callback(202, "restock:p0001", 99)
        self.text(999, "/stock p0001 10")
        self.text(999, "/stock p0001 9")
        self.calls.clear()
        self.bot.shop.process_notifications(self.db, self.products, "TestBot", self.bot.api, now=100)
        self.assertEqual(self.calls, [])
        self.text(999, "/stock p0001 10")
        self.calls.clear()
        self.bot.shop.process_notifications(self.db, self.products, "TestBot", self.bot.api, now=200)
        self.assertEqual([data["chat_id"] for method, data in self.calls], [202])

    def test_untracked_product_stays_untracked(self):
        self.callback(101, "confirm", self.fill_form())
        self.status("cancelled")
        self.assertIsNone(self.stock())

    def test_stock_counted_after_untracked_order_is_not_inflated(self):
        self.callback(101, "confirm", self.fill_form())
        self.text(999, "/stock p0001 20")
        self.status("cancelled")
        self.assertEqual(self.stock(), 20)

    def test_failed_order_save_keeps_stock(self):
        self.text(999, "/stock p0001 25")
        message_id = self.fill_form()
        self.db.execute("""CREATE TRIGGER block_order BEFORE INSERT ON orders
            BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with self.assertRaises(self.bot.sqlite3.IntegrityError):
            self.callback(101, "confirm", message_id)
        self.assertEqual(self.stock(), 25)

    def test_mixed_order_reserves_and_returns_every_model(self):
        self.products["p0002"] = {"sku": "p0002", "name": "Second watch", "price_dh": 80}
        self.bot.save_products(self.products)
        for sku, quantity in (("p0001", 4), ("p0002", 6)):
            self.bot.shop.set_stock(self.db, sku, 10)
            self.db.execute("INSERT INTO basket_items VALUES (101, ?, ?, 'channel')", (sku, quantity))
        items = self.bot.basket_quote(101, self.products, self.db)
        self.bot.confirm_basket(101, {"items": items, "name": "X", "phone": "0612345678",
                                      "city": "Rabat", "address": "Street"}, self.products, self.db)
        self.assertEqual((self.stock(), self.stock("p0002")), (6, 4))
        self.status("cancelled")
        self.assertEqual((self.stock(), self.stock("p0002")), (10, 10))
