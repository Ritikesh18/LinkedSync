import os
from playwright.sync_api import sync_playwright, BrowserContext, Page


_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


class BrowserManager:
    def __init__(self, user_data_dir: str = "browser_data", headless: bool = False):
        self.user_data_dir = os.path.abspath(user_data_dir)
        self.headless = headless
        self._playwright = None
        self._context: BrowserContext = None
        self._page: Page = None

    def start(self) -> Page:
        os.makedirs(self.user_data_dir, exist_ok=True)
        self._playwright = sync_playwright().start()
        self._context = self._playwright.chromium.launch_persistent_context(
            user_data_dir=self.user_data_dir,
            headless=self.headless,
            viewport={"width": 1366, "height": 768},
            user_agent=_USER_AGENT,
            locale="en-US",
            timezone_id="Asia/Kolkata",
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"],
        )
        # Mask automation flags via JS
        self._context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """)
        if self._context.pages:
            self._page = self._context.pages[0]
        else:
            self._page = self._context.new_page()
        return self._page

    def stop(self):
        try:
            if self._context:
                self._context.close()
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass

    @property
    def page(self) -> Page:
        return self._page

    def is_captcha_page(self) -> bool:
        url = self._page.url if self._page else ""
        return "/checkpoint/" in url or "/captcha/" in url

    def new_page(self) -> Page:
        return self._context.new_page()
