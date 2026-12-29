"""Stock and opt-in notifications. Standard library only; no configuration reads."""

import json
import re
import time


TOPICS = {"all": "كاع المنتجات الجداد", "women": "سوايع ديال العيالات",
          "men": "سوايع ديال الرجال", "collections": "تشكيلات جداد"}
MIN_QUANTITY = 10  # Smallest order; fewer pieces left can only be sold in a mixed cart.
TOPIC_PATTERN = re.compile(r"[a-z][a-z0-9_-]{0,23}")


def error_message(exc):
    """Keep raw service diagnostics out of Arabic chat messages."""
    detail = str(exc)
    if isinstance(exc, TelegramError):
        if "message to edit not found" in detail.lower():
            return "الميساج اللي بغيتي تبدّل ما بقاش موجود."
        if exc.code == 429:
            return "كاينين طلبات بزاف فمدة قصيرة. تسنّى شوية وعاود جرّب."
        if exc.code == 403:
            return "البوت ما عندوش الصلاحية. شوف الصلاحيات ديالو."
        return "ما قدرناش نكملو العملية فتيليجرام. شوف الصلاحيات وعاود جرّب."
    if re.search(r"[\u0600-\u06ff]", detail):
        return detail
    return "ما قدرناش نكملو العملية. شوف الاتصال والإعدادات وعاود جرّب."


class TelegramError(RuntimeError):
    def __init__(self, description, code=0, retry_after=0):
        super().__init__(f"Telegram API: {description}")
        self.code = code
        self.retry_after = retry_after


def init_schema(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS inventory (
            sku TEXT PRIMARY KEY, quantity INTEGER NOT NULL CHECK(quantity >= 0)
        );
        CREATE TABLE IF NOT EXISTS product_topics (
            sku TEXT NOT NULL, topic TEXT NOT NULL, PRIMARY KEY(sku, topic)
        );
        CREATE TABLE IF NOT EXISTS arrival_subscriptions (
            chat_id INTEGER NOT NULL, topic TEXT NOT NULL, PRIMARY KEY(chat_id, topic)
        );
        CREATE TABLE IF NOT EXISTS restock_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
            sku TEXT NOT NULL, UNIQUE(chat_id, sku)
        );
        CREATE TABLE IF NOT EXISTS arrival_announcements (sku TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS notification_skus (sku TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS notification_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
            sku TEXT NOT NULL, kind TEXT NOT NULL, topics TEXT NOT NULL DEFAULT '[]',
            request_id INTEGER, status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0, next_attempt REAL NOT NULL DEFAULT 0
        );
        CREATE UNIQUE INDEX IF NOT EXISTS pending_notification
            ON notification_jobs(chat_id, sku, kind) WHERE status='pending';
        CREATE INDEX IF NOT EXISTS notification_due
            ON notification_jobs(status, next_attempt);
        CREATE TABLE IF NOT EXISTS notification_clock (
            id INTEGER PRIMARY KEY CHECK(id=1), next_send REAL NOT NULL
        );
        INSERT OR IGNORE INTO notification_clock VALUES (1, 0);
        INSERT OR IGNORE INTO arrival_announcements SELECT sku FROM published_posts;
        INSERT OR IGNORE INTO arrival_announcements SELECT sku FROM published_albums;
    """)


def stock(db, sku):
    row = db.execute("SELECT quantity FROM inventory WHERE sku=?", (sku,)).fetchone()
    return row[0] if row else None


def sold_out(db, sku):
    """Too few pieces for an order of this product alone."""
    available = stock(db, sku)
    return available is not None and available < MIN_QUANTITY


def write_stock(db, sku, quantity):
    """Caller commits, so stock changes stay atomic with the order that caused them."""
    old = stock(db, sku)
    db.execute("INSERT OR IGNORE INTO notification_skus VALUES (?)", (sku,))
    db.execute("INSERT INTO inventory VALUES (?, ?) ON CONFLICT(sku) DO UPDATE SET quantity=excluded.quantity",
               (sku, quantity))
    if old is not None and old < MIN_QUANTITY <= quantity:
        db.execute("""INSERT OR IGNORE INTO notification_jobs(chat_id, sku, kind, request_id)
            SELECT chat_id, sku, 'restock', id FROM restock_requests WHERE sku=?""", (sku,))


def set_stock(db, sku, quantity):
    with db:
        write_stock(db, sku, quantity)


class OutOfStock(RuntimeError):
    def __init__(self, sku, available):
        super().__init__(f"المخزون ديال {sku} ما كافيش: باقي {available}.")


def take_stock(db, items):
    """Reserve ordered pieces; caller commits. Untracked products are not reserved."""
    taken = {}
    for item in items:
        available = stock(db, item["sku"])
        if available is None:
            continue
        if available < item["quantity"]:
            raise OutOfStock(item["sku"], available)
        write_stock(db, item["sku"], available - item["quantity"])
        taken[item["sku"]] = item["quantity"]
    return taken


def return_stock(db, taken):
    """Put reserved pieces back; caller commits."""
    for sku, quantity in taken.items():
        write_stock(db, sku, (stock(db, sku) or 0) + quantity)


def topics(db):
    return {**TOPICS, **{row[0]: TOPICS.get(row[0], row[0])
                        for row in db.execute("SELECT DISTINCT topic FROM product_topics")}}


def eligible(db, job):
    if job["kind"] == "restock":
        return db.execute("SELECT 1 FROM restock_requests WHERE id=? AND chat_id=? AND sku=?",
                          (job["request_id"], job["chat_id"], job["sku"])).fetchone() is not None
    selected = {row[0] for row in db.execute(
        "SELECT topic FROM arrival_subscriptions WHERE chat_id=?", (job["chat_id"],))}
    return bool(selected.intersection(json.loads(job["topics"])))


def stop_notifications(db, chat_id):
    with db:
        db.execute("DELETE FROM arrival_subscriptions WHERE chat_id=?", (chat_id,))
        db.execute("DELETE FROM restock_requests WHERE chat_id=?", (chat_id,))
        db.execute("UPDATE notification_jobs SET status='cancelled' WHERE chat_id=? AND status='pending'", (chat_id,))


def preferences(db, products, chat_id, send):
    selected = {row[0] for row in db.execute(
        "SELECT topic FROM arrival_subscriptions WHERE chat_id=?", (chat_id,))}
    choices = topics(db)
    choices.update({topic: TOPICS.get(topic, topic) for topic in selected})
    rows = [[(("🔕 نوقف: " if topic in selected else "🔔 نشترك: ") + label,
              f"arrival:{'off' if topic in selected else 'on'}:{topic}")]
            for topic, label in choices.items()]
    rows += [[("نوقف التنبيه ديال: " + products.get(row[0], {}).get("name", row[0]), f"unrestock:{row[0]}")]
             for row in db.execute("SELECT sku FROM restock_requests WHERE chat_id=?", (chat_id,))]
    rows.append([("🔕 نوقف كاع التنبيهات", "notifications:off")])
    # Keep unusually large catalogs within Telegram's keyboard/message limits.
    for offset in range(0, len(rows), 40):
        send(chat_id, "🔔 تنبيهات LuxeVista\nاختار شنو بغيتي نخبروك عليه. ما غادي نصيفطو ليك والو بلا ما تختار.\n"
             "غادي نخبروك مرة وحدة ملي يرجع المنتج. باش توقف كلشي: /notifications off", rows[offset:offset + 40])


def notification_callback(db, products, chat_id, command, send):
    if command == "notifications:off":
        stop_notifications(db, chat_id)
        send(chat_id, "وقفنا كاع التنبيهات. إلا بغيتي ترجع تشترك، كتب /notifications")
    elif command.startswith("arrival:"):
        parts = command.split(":")
        if len(parts) != 3 or parts[1] not in ("on", "off"):
            return True
        action, topic = parts[1:]
        if not TOPIC_PATTERN.fullmatch(topic) or (action == "on" and topic not in topics(db)):
            send(chat_id, "هاد الفئة ما بقاتش. كتب /notifications باش تختار من جديد.")
            return True
        with db:
            if action == "on":
                db.execute("INSERT OR IGNORE INTO arrival_subscriptions VALUES (?, ?)", (chat_id, topic))
            else:
                db.execute("DELETE FROM arrival_subscriptions WHERE chat_id=? AND topic=?", (chat_id, topic))
                for job in db.execute("SELECT * FROM notification_jobs WHERE chat_id=? AND kind='arrival' AND status='pending'",
                                      (chat_id,)).fetchall():
                    if not eligible(db, job):
                        db.execute("UPDATE notification_jobs SET status='cancelled' WHERE id=?", (job["id"],))
        preferences(db, products, chat_id, send)
    elif command.startswith("restock:"):
        sku = command[len("restock:"):]
        if sku not in products:
            send(chat_id, "هاد المنتج ما بقاش متوفر.")
        elif not sold_out(db, sku):
            send(chat_id, "هاد المنتج موجود دابا. كتب /start باش تطلبو.")
        else:
            with db:
                db.execute("INSERT OR IGNORE INTO notification_skus VALUES (?)", (sku,))
                db.execute("INSERT OR IGNORE INTO restock_requests(chat_id, sku) VALUES (?, ?)", (chat_id, sku))
            send(chat_id, "✅ غادي نخبروك مرة وحدة ملي يرجع هاد المنتج. باش تبدّل التنبيهات: /notifications",
                 [[("نوقف هاد التنبيه", f"unrestock:{sku}")]])
    elif command.startswith("unrestock:"):
        sku = command[len("unrestock:"):]
        with db:
            db.execute("DELETE FROM restock_requests WHERE chat_id=? AND sku=?", (chat_id, sku))
            db.execute("UPDATE notification_jobs SET status='cancelled' WHERE chat_id=? AND sku=? AND kind='restock' AND status='pending'",
                       (chat_id, sku))
        send(chat_id, "صافي، وقفنا التنبيه ديال هاد المنتج.")
    else:
        return False
    return True


def queue_arrival(db, sku):
    """Caller commits together with publication; snapshot only existing opt-ins."""
    if not db.execute("INSERT OR IGNORE INTO arrival_announcements VALUES (?)", (sku,)).rowcount:
        return False
    db.execute("INSERT OR IGNORE INTO notification_skus VALUES (?)", (sku,))
    product_topics = ["all"] + [row[0] for row in db.execute("SELECT topic FROM product_topics WHERE sku=?", (sku,))]
    subscribers = db.execute("""SELECT DISTINCT chat_id FROM arrival_subscriptions
        WHERE topic='all' OR topic IN (SELECT topic FROM product_topics WHERE sku=?)""", (sku,)).fetchall()
    db.executemany("INSERT OR IGNORE INTO notification_jobs(chat_id, sku, kind, topics) VALUES (?, ?, 'arrival', ?)",
                   ((row[0], sku, json.dumps(product_topics)) for row in subscribers))
    return True


def admin_command(db, products, chat_id, command, send):
    """Call only after verifying the configured admin and private chat."""
    parts = command.split()
    if len(parts) < 2 or parts[1] not in products:
        send(chat_id, "للمخزون: /stock ثم رمز المنتج والكمية، للفئات: /category ثم رمز المنتج ورموز الفئات، للإعلان: /announce ثم رمز المنتج.\nاختر رمز منتج موجود.")
        return
    action, sku = parts[:2]
    if action == "/stock":
        if len(parts) == 2:
            quantity = stock(db, sku)
            send(chat_id, f"{sku}: " + (f"{quantity} قطعة متاحة للبيع، من غير القطع المحجوزة فالطلبات." if quantity is not None else "المخزون ما متحددش. صيفط /stock ومن بعد رمز المنتج والكمية."))
        elif len(parts) == 3 and re.fullmatch(r"[0-9]{1,6}", parts[2]):
            set_stock(db, sku, int(parts[2]))
            send(chat_id, f"المتاح للبيع من {sku}: {int(parts[2])}، من غير القطع المحجوزة فالطلبات. "
                 + ("سالَا، والزبون يقدر يطلب تنبيه." if parts[2].strip("0") == ""
                    else f"أقل من {MIN_QUANTITY} قطع: الزبون يقدر غير يزيدهم للسلة مع موديلات أخرى، ولا يطلب تنبيه." if sold_out(db, sku)
                    else "أُضيفت تنبيهات التوفر المستحقة تلقائيًا إلى قائمة الإرسال."))
        else:
            send(chat_id, "أرسل /stock ثم رمز المنتج ثم الكمية (عدد صحيح من ٠ إلى ٩٩٩٩٩٩) لتحديد إجمالي المخزون.")
    elif action == "/category":
        if len(parts) == 2:
            labels = [row[0] for row in db.execute("SELECT topic FROM product_topics WHERE sku=? ORDER BY topic", (sku,))]
            send(chat_id, f"{sku}: " + (", ".join(labels) or "ما كايناش فئات. صيفط /category ومن بعد رمز المنتج ورموز الفئات."))
        elif (len(parts) <= 7 and all(TOPIC_PATTERN.fullmatch(topic) and topic not in ("all", "none") for topic in parts[2:])) or parts[2:] == ["none"]:
            with db:
                db.execute("INSERT OR IGNORE INTO notification_skus VALUES (?)", (sku,))
                db.execute("DELETE FROM product_topics WHERE sku=?", (sku,))
                if parts[2:] != ["none"]:
                    db.executemany("INSERT OR IGNORE INTO product_topics VALUES (?, ?)", ((sku, topic) for topic in parts[2:]))
            send(chat_id, f"تم تحديث فئات {sku}. حددها قبل أول /publish أو /announce.")
        else:
            send(chat_id, "أدخل حتى ٥ رموز فئات بالأحرف اللاتينية الصغيرة والأرقام و_ أو -، بحد أقصى ٢٤ حرفًا. مثال: /category p0001 women collections. أرسل none للحذف.")
    elif action == "/announce":
        if len(parts) != 2:
            send(chat_id, "أرسل /announce ثم رمز المنتج")
            return
        with db:
            queued = queue_arrival(db, sku)
        send(chat_id, "وجدنا تنبيهات الجديد باش يتصيفطو للمشتركين اللي كاينين دابا." if queued else "سبق علنّا على هاد المنتج. ما غاديش نعاودو نفس التنبيهات.")


def process_notifications(db, products, username, api, now=None):
    """Deliver at most one due alert per tick; persisted retries survive restarts."""
    now = time.time() if now is None else now
    if db.execute("SELECT next_send FROM notification_clock WHERE id=1").fetchone()[0] > now:
        return
    job = db.execute("SELECT * FROM notification_jobs WHERE status='pending' AND next_attempt<=? ORDER BY next_attempt, id LIMIT 1",
                     (now,)).fetchone()
    if not job:
        return
    product = products.get(job["sku"])
    if not product or not eligible(db, job):
        with db:
            db.execute("UPDATE notification_jobs SET status='cancelled' WHERE id=?", (job["id"],))
            if not product and job["kind"] == "restock":
                db.execute("DELETE FROM restock_requests WHERE id=?", (job["request_id"],))
        return
    if sold_out(db, job["sku"]):
        with db:
            db.execute("UPDATE notification_jobs SET next_attempt=? WHERE id=?", (now + 60, job["id"]))
        return
    title = "🔔 رجع متوفر" if job["kind"] == "restock" else "✨ جديد LuxeVista"
    markup = {"inline_keyboard": [[{"text": "🛒 طلب دابا",
               "url": f"https://t.me/{username}?start=p_{job['sku']}_{job['kind']}"}],
               [{"text": "🔕 نوقف كاع التنبيهات", "callback_data": "notifications:off"}]]}
    with db:
        # At most one notification per second, including across restarts.
        db.execute("UPDATE notification_clock SET next_send=? WHERE id=1", (now + 1,))
    try:
        api("sendMessage", {"chat_id": job["chat_id"],
            "text": f"{title}\n{product['name']}\n{product['price_dh']} DH\n\nباش تبدّل التنبيهات: /notifications",
            "reply_markup": json.dumps(markup, ensure_ascii=False)})
    except RuntimeError as exc:
        if getattr(exc, "code", 0) == 403:
            stop_notifications(db, job["chat_id"])
            return
        delay = max(getattr(exc, "retry_after", 0), min(30 * 2 ** min(job["attempts"], 7), 3600))
        with db:
            db.execute("UPDATE notification_jobs SET attempts=attempts+1, next_attempt=? WHERE id=?", (now + delay, job["id"]))
            if getattr(exc, "code", 0) == 429:
                db.execute("UPDATE notification_clock SET next_send=? WHERE id=1", (now + delay,))
        print(f"Notification #{job['id']} deferred; retry in {delay}s.")
        return
    with db:
        db.execute("UPDATE notification_jobs SET status='sent' WHERE id=?", (job["id"],))
        if job["kind"] == "restock":
            db.execute("DELETE FROM restock_requests WHERE id=?", (job["request_id"],))
