"""Offline checks for customer status messages and their retries."""
import time

from test_bot import BotTestCase


class StatusMessageTests(BotTestCase):
    def setUp(self):
        super().setUp()
        self.insert_order(101, "Customer X")
        self.insert_order(202, "Customer Y")
        for order in self.db.execute("SELECT * FROM orders").fetchall():
            self.bot.admin.order_buttons(self.db, order)  # Assign button references.
        self.error = None
        self.bot.api = self.flaky_api

    def flaky_api(self, method, data=None, timeout=15):
        if self.error and method == "sendMessage" and data["chat_id"] == 101:
            raise self.error
        return self.api(method, data, timeout)

    def status(self, status):
        order = self.db.execute("SELECT * FROM orders WHERE id=1").fetchone()
        action = f"adm:s:{order['admin_key']}:{order['status_version']}:{status}"
        self.callback(999, action, 50)
        self.assertEqual(self.db.execute("SELECT status FROM orders WHERE id=1").fetchone()[0], status)
        return action

    def to(self, chat_id):
        return [data["text"] for method, data in self.calls if method == "sendMessage" and data["chat_id"] == chat_id]

    def retry(self, after=0):
        self.bot.admin.retry_status_messages(self.db, self.bot.send, now=time.time() + after)

    def pending(self):
        return self.db.execute("SELECT count(*) FROM status_message_retries").fetchone()[0]

    def test_shipped_and_delivered_each_message_only_the_customer_once(self):
        for status, words in (("shipped", "تصيفط"), ("delivered", "توصّل")):
            self.calls.clear()
            action = self.status(status)
            self.callback(999, action, 50)
            self.assertEqual(len(self.to(101)), 1)
            self.assertIn("#1 " + words, self.to(101)[0])
            self.assertIn("Test watch", self.to(101)[0])
            self.assertEqual(self.to(202), [])

    def test_cancel_and_reopen_send_nothing(self):
        self.status("cancelled")
        self.status("new")
        self.assertEqual(self.to(101), [])

    def test_failed_message_retries_after_restart_and_sends_once(self):
        self.error = RuntimeError("connection lost")
        self.status("shipped")
        self.assertEqual(self.db.execute("SELECT status FROM orders WHERE id=1").fetchone()[0], "shipped")
        self.db.close()
        self.db = self.bot.connect()
        self.error = None
        self.retry()
        self.assertEqual(self.to(101), [])
        self.retry(after=60)
        self.retry(after=9999)
        self.assertEqual(len(self.to(101)), 1)
        self.assertEqual(self.pending(), 0)

    def test_newer_status_replaces_waiting_message(self):
        self.error = RuntimeError("connection lost")
        self.status("shipped")
        self.error = None
        self.status("delivered")
        self.retry(after=9999)
        self.assertEqual(len(self.to(101)), 1)
        self.assertIn("توصّل", self.to(101)[0])

    def test_deleted_order_drops_waiting_message(self):
        self.error = RuntimeError("connection lost")
        self.status("shipped")
        self.error = None
        self.text(999, "/delete 1")
        self.retry(after=9999)
        self.assertEqual((self.to(101), self.pending()), ([], 0))

    def test_blocked_customer_is_reported_without_retry(self):
        self.error = self.bot.shop.TelegramError("Forbidden: bot was blocked by the user", 403)
        self.status("shipped")
        self.assertEqual(self.pending(), 0)
        self.assertIn("تاصل بيه مباشرة", self.to(999)[-1])

    def test_admin_is_told_once_when_retries_run_out(self):
        self.error = RuntimeError("connection lost")
        self.status("shipped")
        self.calls.clear()
        for attempt in range(1, 12):
            self.retry(after=attempt * 10000)
        self.assertEqual(self.pending(), 0)
        self.assertEqual(len(self.to(999)), 1)
        self.assertIn("0612345678", self.to(999)[0])

    def test_rate_limit_delay_is_respected(self):
        self.error = self.bot.shop.TelegramError("Too Many Requests", 429, 500)
        self.status("shipped")
        self.error = None
        self.retry(after=400)
        self.assertEqual(self.to(101), [])
        self.retry(after=600)
        self.assertEqual(len(self.to(101)), 1)
