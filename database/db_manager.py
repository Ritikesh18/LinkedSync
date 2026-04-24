import sqlite3
from datetime import date


class DBManager:
    def __init__(self, db_path: str = "linkedin_tool.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS contacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_url TEXT UNIQUE,
                    name TEXT,
                    headline TEXT,
                    company TEXT,
                    status TEXT,
                    contacted_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT PRIMARY KEY,
                    sent_count INTEGER DEFAULT 0
                )
            """)
            conn.commit()

    # ── Deduplication ─────────────────────────────────────────────────────────

    def is_contacted(self, profile_url: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "SELECT id FROM contacts WHERE profile_url = ?", (profile_url,)
            )
            return cur.fetchone() is not None

    def mark_contacted(self, profile_url: str, name: str, headline: str, company: str, status: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO contacts (profile_url, name, headline, company, status)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(profile_url) DO UPDATE SET
                    status = excluded.status,
                    contacted_at = CURRENT_TIMESTAMP
            """, (profile_url, name, headline, company, status))
            conn.commit()

    # ── Rate limiting ──────────────────────────────────────────────────────────

    def get_today_sent_count(self) -> int:
        today = date.today().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "SELECT sent_count FROM daily_stats WHERE date = ?", (today,)
            )
            row = cur.fetchone()
            return row[0] if row else 0

    def increment_today_count(self):
        today = date.today().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO daily_stats (date, sent_count) VALUES (?, 1)
                ON CONFLICT(date) DO UPDATE SET sent_count = sent_count + 1
            """, (today,))
            conn.commit()

    # ── History ────────────────────────────────────────────────────────────────

    def get_all_contacts(self) -> list:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "SELECT name, headline, company, status, contacted_at "
                "FROM contacts ORDER BY contacted_at DESC"
            )
            return cur.fetchall()

    def get_total_sent(self) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "SELECT COUNT(*) FROM contacts WHERE status = 'sent'"
            )
            return cur.fetchone()[0]
