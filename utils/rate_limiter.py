class RateLimiter:
    def __init__(self, db, daily_limit: int = 20):
        self.db = db
        self.daily_limit = daily_limit

    def can_send(self) -> bool:
        return self.db.get_today_sent_count() < self.daily_limit

    def record_send(self):
        self.db.increment_today_count()

    def get_remaining(self) -> int:
        return max(0, self.daily_limit - self.db.get_today_sent_count())

    def get_used_today(self) -> int:
        return self.db.get_today_sent_count()
