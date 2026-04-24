import random
import time


class HumanBehavior:
    def __init__(self, min_delay: float = 10.0, max_delay: float = 25.0):
        self.min_delay = min_delay
        self.max_delay = max_delay

    def random_delay(self, min_s: float = None, max_s: float = None):
        lo = min_s if min_s is not None else self.min_delay
        hi = max_s if max_s is not None else self.max_delay
        time.sleep(random.uniform(lo, hi))

    def short_delay(self):
        time.sleep(random.uniform(0.8, 2.0))

    def micro_delay(self):
        time.sleep(random.uniform(0.3, 0.8))

    def scroll_page(self, page, scrolls: int = 3):
        for _ in range(scrolls):
            amount = random.randint(300, 800)
            page.evaluate(f"window.scrollBy(0, {amount})")
            time.sleep(random.uniform(0.6, 1.4))

    def scroll_to_element(self, element):
        element.scroll_into_view_if_needed()
        time.sleep(random.uniform(0.3, 0.6))

    def type_human(self, element, text: str):
        for char in text:
            element.type(char, delay=random.randint(60, 160))
            if random.random() < 0.04:
                time.sleep(random.uniform(0.15, 0.35))
