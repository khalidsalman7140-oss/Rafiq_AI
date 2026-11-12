import sqlite3
import threading
import json

class Memory:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS processed_updates (
                update_id TEXT PRIMARY KEY
            )""")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        return db

    def get_history(self, chat_id, limit=12):
        with self.lock, self._connect() as db:
            rows = db.execute(
                "SELECT role, content FROM messages WHERE chat_id=? ORDER BY id DESC LIMIT ?",
                (chat_id, limit)
            ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def add_exchange(self, chat_id, user_text, assistant_text, update_id=None):
        with self.lock, self._connect() as db:
            db.execute("INSERT INTO messages(chat_id, role, content) VALUES(?,?,?)",
                       (chat_id, "user", user_text))
            db.execute("INSERT INTO messages(chat_id, role, content) VALUES(?,?,?)",
                       (chat_id, "assistant", assistant_text))
            if update_id:
                db.execute("INSERT OR IGNORE INTO processed_updates(update_id) VALUES(?)",
                           (update_id,))

    def was_processed(self, update_id):
        with self.lock, self._connect() as db:
            return db.execute(
                "SELECT 1 FROM processed_updates WHERE update_id=?", (update_id,)
            ).fetchone() is not None
