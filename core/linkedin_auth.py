import time
import logging
from playwright.sync_api import Page

logger = logging.getLogger("linkedin_tool")

LINKEDIN_HOME = "https://www.linkedin.com"
FEED_URL = "https://www.linkedin.com/feed"
LOGIN_URL = "https://www.linkedin.com/login"


class LinkedInAuth:
    def __init__(self, page: Page):
        self.page = page

    def is_logged_in(self) -> bool:
        try:
            self.page.goto(LINKEDIN_HOME, wait_until="domcontentloaded", timeout=15000)
            time.sleep(2)
            url = self.page.url
            return "feed" in url or "mynetwork" in url or "messaging" in url
        except Exception as e:
            logger.warning(f"Login check error: {e}")
            return False

    def navigate_to_login(self):
        self.page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=15000)

    def auto_login(self, email: str, password: str) -> bool:
        """Attempt automated login. Returns True if successful."""
        try:
            self.page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=15000)
            time.sleep(1)

            email_field = self.page.wait_for_selector("#username", timeout=5000)
            email_field.fill(email)
            time.sleep(0.5)

            pw_field = self.page.wait_for_selector("#password", timeout=5000)
            pw_field.fill(password)
            time.sleep(0.5)

            self.page.click('button[type="submit"]')

            # Wait for redirect (up to 30s — user may need to do 2FA)
            deadline = time.time() + 30
            while time.time() < deadline:
                time.sleep(2)
                url = self.page.url
                if "feed" in url or "mynetwork" in url:
                    return True
                if "challenge" in url or "checkpoint" in url:
                    logger.info("2FA/challenge page detected — waiting for user...")
                    # Give user up to 2 more minutes for 2FA
                    extra_deadline = time.time() + 120
                    while time.time() < extra_deadline:
                        time.sleep(2)
                        if "feed" in self.page.url or "mynetwork" in self.page.url:
                            return True
                    return False
            return False
        except Exception as e:
            logger.error(f"Auto-login error: {e}")
            return False

    def wait_for_manual_login(self, timeout_seconds: int = 300,
                               progress_callback=None) -> bool:
        """Block until user manually logs in or timeout."""
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            time.sleep(2)
            url = self.page.url
            if "feed" in url or "mynetwork" in url or "messaging" in url:
                return True
            if progress_callback:
                remaining = int(deadline - time.time())
                progress_callback(f"Waiting for login... ({remaining}s remaining)")
        return False

    def get_profile_name(self) -> str:
        try:
            self.page.goto("https://www.linkedin.com/in/me/",
                           wait_until="domcontentloaded", timeout=10000)
            time.sleep(2)
            for sel in ["h1.text-heading-xlarge", "h1[class*='heading']", "h1"]:
                el = self.page.query_selector(sel)
                if el:
                    name = el.inner_text().strip()
                    if name:
                        return name
        except Exception:
            pass
        return "LinkedIn User"
