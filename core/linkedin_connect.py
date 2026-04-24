import time
import logging
import threading
from typing import Dict, Callable, Optional

logger = logging.getLogger("linkedin_tool")


class LinkedInConnect:
    def __init__(self, page, human, rate_limiter, db, stop_event: threading.Event = None):
        self.page = page
        self.human = human
        self.rate_limiter = rate_limiter
        self.db = db
        self.stop_event = stop_event

    # ── Public ────────────────────────────────────────────────────────────────

    def send_requests(
        self,
        people: list,
        message_template: str = "",
        progress_cb: Callable = None,
        status_cb: Callable = None,
    ) -> Dict:
        results = {"sent": 0, "skipped": 0, "failed": 0, "stopped": False}

        for i, person in enumerate(people):
            if self.stop_event and self.stop_event.is_set():
                results["stopped"] = True
                break

            name = person.get("name", "")
            url = person.get("profile_url", "")

            # Rate limit check
            if not self.rate_limiter.can_send():
                if status_cb:
                    status_cb("Daily limit reached. Stopping.")
                logger.warning("Daily limit reached — stopping.")
                results["stopped"] = True
                break

            # Deduplication
            if self.db.is_contacted(url):
                logger.info(f"Already contacted {name}, skipping.")
                results["skipped"] += 1
                if progress_cb:
                    progress_cb(i + 1, len(people), name, "skipped")
                continue

            if status_cb:
                status_cb(f"Connecting with {name}...")

            success = self._send_one(person, message_template)

            self.db.mark_contacted(
                url, name,
                person.get("headline", ""),
                person.get("company", ""),
                "sent" if success else "failed",
            )

            if success:
                self.rate_limiter.record_send()
                results["sent"] += 1
                logger.info(f"[OK] Connected with {name}")
            else:
                results["failed"] += 1
                logger.warning(f"[FAIL] Could not connect with {name}")

            if progress_cb:
                progress_cb(i + 1, len(people), name, "sent" if success else "failed")

            # Human delay between requests
            if i < len(people) - 1:
                self.human.random_delay()

        return results

    # ── Core connection flow ──────────────────────────────────────────────────

    def _send_one(self, person: Dict, message_template: str) -> bool:
        url = person.get("profile_url", "")
        if not url:
            return False

        try:
            self._goto(url)
            self._check_captcha()

            # Find and click Connect
            connected = self._click_connect_button(person.get("name", ""))
            if not connected:
                return False

            self.human.short_delay()

            # Handle "How do you know" modal
            self._handle_how_do_you_know()

            # Handle send invite modal
            return self._handle_send_modal(message_template, person.get("name", ""))

        except CaptchaException:
            logger.error("CAPTCHA detected — stopping send.")
            raise
        except InviteLimitException:
            logger.error("LinkedIn weekly invite limit reached — stopping.")
            raise
        except Exception as e:
            logger.error(f"Error connecting with {person.get('name', '?')}: {e}")
            return False

    def _click_connect_button(self, person_name: str) -> bool:
        """Try to find and click the Connect button. Returns True if clicked."""
        # Strategy 1: Direct Connect button visible in profile header
        direct_selectors = [
            "button[aria-label*='Connect']",
            ".pv-s-profile-actions button:has-text('Connect')",
            "div.ph5 button:has-text('Connect')",
            "main section button:has-text('Connect')",
        ]
        btn = self._find_visible(direct_selectors, timeout=4000)
        if btn:
            self.human.scroll_to_element(btn)
            btn.click()
            return True

        # Strategy 2: Connect is inside a "More" dropdown
        more_selectors = [
            "button[aria-label='More actions']",
            "button[aria-label*='More']",
            "div.ph5 button:has-text('More')",
            "button.artdeco-dropdown__trigger:has-text('More')",
        ]
        more_btn = self._find_visible(more_selectors, timeout=4000)
        if more_btn:
            more_btn.click()
            self.human.micro_delay()
            # Now look for Connect inside the dropdown
            connect_in_menu = self._find_visible([
                "div[role='button']:has-text('Connect')",
                "li.artdeco-dropdown__item:has-text('Connect')",
                "span.display-flex:has-text('Connect')",
            ], timeout=3000)
            if connect_in_menu:
                connect_in_menu.click()
                return True
            # Close the dropdown if Connect not found
            self.page.keyboard.press("Escape")

        logger.warning(f"Connect button not found for {person_name}")
        return False

    def _handle_how_do_you_know(self):
        """If 'How do you know X?' modal appears, auto-select Other."""
        try:
            other_btn = self.page.wait_for_selector(
                "button[aria-label='Other'], label:has-text('Other')",
                timeout=3000
            )
            if other_btn:
                other_btn.click()
                self.human.micro_delay()
                logger.debug("Auto-selected 'Other' in how-do-you-know modal")
                # Click Next/Continue if present
                next_btn = self._find_visible([
                    "button:has-text('Next')",
                    "button:has-text('Continue')",
                ], timeout=2000)
                if next_btn:
                    next_btn.click()
                    self.human.micro_delay()
        except Exception:
            pass  # Modal didn't appear — that's fine

    def _handle_send_modal(self, message_template: str, name: str) -> bool:
        """Handle the 'Send invite' modal. Returns True if sent."""
        # Check for invite limit message in the page/modal
        try:
            limit_text = self.page.query_selector(
                ":text('weekly invitation limit'), :text('invitation limit')"
            )
            if limit_text and limit_text.is_visible():
                raise InviteLimitException()
        except InviteLimitException:
            raise
        except Exception:
            pass

        # Wait for the send modal
        modal = None
        for sel in [
            ".artdeco-modal",
            "[data-test-modal]",
            "div[role='dialog']",
            ".send-invite",
        ]:
            try:
                modal = self.page.wait_for_selector(sel, timeout=4000)
                if modal and modal.is_visible():
                    break
            except Exception:
                modal = None

        if not modal:
            # Some profiles skip the modal (already shows Pending after click)
            return self._is_now_pending()

        # If we have a message, try to add a note
        if message_template and message_template.strip():
            try:
                add_note_btn = self._find_visible([
                    "button[aria-label='Add a note']",
                    "button:has-text('Add a note')",
                ], timeout=3000)
                if add_note_btn:
                    add_note_btn.click()
                    self.human.micro_delay()

                    textarea = self._find_visible([
                        "textarea[name='message']",
                        "textarea#custom-message",
                        "textarea[class*='message']",
                    ], timeout=3000)
                    if textarea:
                        first_name = name.split()[0] if name else "there"
                        msg = message_template.replace("{name}", first_name)[:300]
                        textarea.fill(msg)
                        self.human.micro_delay()
            except Exception as e:
                logger.debug(f"Could not add note: {e}")

        # Click Send now / Send without a note
        send_selectors = [
            "button[aria-label='Send now']",
            "button[aria-label='Send without a note']",
            "button:has-text('Send now')",
            "button:has-text('Send without a note')",
            ".artdeco-modal__actionbar button.artdeco-button--primary",
        ]
        send_btn = self._find_visible(send_selectors, timeout=5000)
        if send_btn:
            send_btn.click()
            self.human.micro_delay()
            logger.debug("Clicked send button")
            return True

        logger.warning("Could not find Send button in modal")
        return False

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _goto(self, url: str):
        self.page.goto(url, wait_until="domcontentloaded", timeout=20000)
        self.page.wait_for_load_state("networkidle", timeout=12000)
        self.human.short_delay()

    def _check_captcha(self):
        url = self.page.url
        if "/checkpoint/" in url or "/captcha/" in url:
            raise CaptchaException()

    def _is_now_pending(self) -> bool:
        try:
            pending = self.page.wait_for_selector(
                "button:has-text('Pending'), span:has-text('Pending'), "
                "button[aria-label*='Pending']",
                timeout=3000,
            )
            return pending is not None and pending.is_visible()
        except Exception:
            return False

    def _find_visible(self, selectors: list, timeout: int = 3000):
        for sel in selectors:
            try:
                el = self.page.wait_for_selector(sel, timeout=timeout)
                if el and el.is_visible():
                    return el
            except Exception:
                continue
        return None


class CaptchaException(Exception):
    pass


class InviteLimitException(Exception):
    pass
