import time
import logging
from typing import List, Dict, Optional, Callable
from urllib.parse import quote_plus

logger = logging.getLogger("linkedin_tool")

# Selectors with multiple fallbacks — ordered by reliability
PERSON_CARD_SELECTORS = [
    "li.reusable-search__result-container",
    "li[class*='result-container']",
    "div.entity-result",
]

NAME_SELECTORS = [
    ".entity-result__title-text a span[aria-hidden='true']",
    ".entity-result__title-text span[aria-hidden]",
    "span[aria-hidden='true']",
]

HEADLINE_SELECTORS = [
    ".entity-result__primary-subtitle",
    "[class*='primary-subtitle']",
    ".entity-result__summary",
]

COMPANY_SELECTORS = [
    ".entity-result__secondary-subtitle",
    "[class*='secondary-subtitle']",
]

PROFILE_URL_SELECTORS = [
    "a.app-aware-link[href*='/in/']",
    "a[href*='/in/']",
]

NEXT_PAGE_SELECTORS = [
    "button[aria-label='Next']",
    "button.artdeco-pagination__button--next",
]


class LinkedInSearch:
    def __init__(self, page, human: "HumanBehavior", stop_event=None):
        self.page = page
        self.human = human
        self.stop_event = stop_event

    # ── Public ────────────────────────────────────────────────────────────────

    def search_people(
        self,
        keywords: str,
        location: str = "",
        industry: str = "",
        max_results: int = 50,
        progress_cb: Callable = None,
    ) -> List[Dict]:
        people: List[Dict] = []
        url = (
            "https://www.linkedin.com/search/results/people/"
            f"?keywords={quote_plus(keywords)}&origin=GLOBAL_SEARCH_HEADER"
        )
        logger.info(f"Navigating to search: {url}")
        self._goto(url)
        self.human.random_delay(2, 4)

        # Apply filters
        if location:
            self._apply_filter("Locations", location)
        if industry:
            self._apply_filter("Industry", industry)

        page_num = 1
        while len(people) < max_results:
            if self.stop_event and self.stop_event.is_set():
                break

            page_people = self._extract_page()
            added = 0
            for p in page_people:
                if len(people) >= max_results:
                    break
                if not any(x["profile_url"] == p["profile_url"] for x in people):
                    people.append(p)
                    added += 1
                    if progress_cb:
                        progress_cb(len(people), max_results, p["name"])

            logger.info(f"Page {page_num}: found {added} new people (total {len(people)})")

            if len(people) >= max_results:
                break
            if not self._next_page():
                logger.info("No more pages.")
                break
            page_num += 1
            self.human.random_delay(2, 4)

        return people[:max_results]

    # ── Filter helpers ────────────────────────────────────────────────────────

    def _apply_filter(self, filter_name: str, value: str):
        try:
            # Click the filter button
            btn = self._find_one([
                f"button[aria-label*='{filter_name}']",
                f"button:text('{filter_name}')",
                f"button:has-text('{filter_name}')",
            ], timeout=5000)
            if not btn:
                logger.warning(f"Filter button '{filter_name}' not found")
                return
            btn.click()
            self.human.short_delay()

            # Type the value in search box
            inp = self._find_one([
                f"input[placeholder*='{filter_name.lower()}']",
                "input[placeholder*='location']" if "Loc" in filter_name else "input[placeholder*='industry']",
                ".search-basic-typeahead input",
                "input[role='combobox']",
            ], timeout=5000)
            if not inp:
                logger.warning(f"Filter input for '{filter_name}' not found")
                self._close_modal()
                return
            inp.fill(value)
            self.human.short_delay()

            # Click first suggestion
            suggestion = self._find_one([
                "div[class*='typeahead'] li:first-child",
                "li.basic-typeahead__selectable",
                "div[role='option']:first-of-type",
                ".search-typeahead-v2__hit",
            ], timeout=5000)
            if suggestion:
                suggestion.click()
                self.human.short_delay()

            # Click "Show results" / "Apply"
            apply_btn = self._find_one([
                "button:has-text('Show results')",
                "button:has-text('Apply')",
                "button[aria-label*='Apply']",
            ], timeout=5000)
            if apply_btn:
                apply_btn.click()
                self.page.wait_for_load_state("networkidle", timeout=12000)
                self.human.random_delay(1, 3)
            logger.info(f"Applied filter '{filter_name}': {value}")
        except Exception as e:
            logger.warning(f"Filter '{filter_name}' failed: {e}")
            self._close_modal()

    def _close_modal(self):
        try:
            esc = self._find_one(["button[aria-label='Dismiss']", "button:has-text('Cancel')"], timeout=2000)
            if esc:
                esc.click()
        except Exception:
            pass

    # ── Extraction ────────────────────────────────────────────────────────────

    def _extract_page(self) -> List[Dict]:
        people = []
        self.human.scroll_page(self.page, scrolls=4)
        time.sleep(1)

        cards = self._find_all(PERSON_CARD_SELECTORS)
        if not cards:
            logger.warning("No person cards found on page")
            return people

        for card in cards:
            try:
                person = self._extract_person(card)
                if person:
                    people.append(person)
            except Exception as e:
                logger.debug(f"Card extraction error: {e}")

        return people

    def _extract_person(self, card) -> Optional[Dict]:
        # Name
        name = self._text_from(card, NAME_SELECTORS)
        if not name or name.lower() in ("linkedin member", ""):
            return None

        # Profile URL
        profile_url = ""
        for sel in PROFILE_URL_SELECTORS:
            el = card.query_selector(sel)
            if el:
                href = el.get_attribute("href") or ""
                if "/in/" in href:
                    profile_url = href.split("?")[0].rstrip("/")
                    break
        if not profile_url:
            return None

        headline = self._text_from(card, HEADLINE_SELECTORS)
        company = self._text_from(card, COMPANY_SELECTORS)

        return {
            "name": name,
            "headline": headline,
            "company": company,
            "profile_url": profile_url,
            "status": "pending",
        }

    # ── Pagination ────────────────────────────────────────────────────────────

    def _next_page(self) -> bool:
        btn = self._find_one(NEXT_PAGE_SELECTORS, timeout=5000)
        if not btn:
            return False
        try:
            is_disabled = btn.get_attribute("disabled") or btn.get_attribute("aria-disabled")
            if is_disabled and is_disabled != "false":
                return False
            btn.click()
            self.page.wait_for_load_state("networkidle", timeout=15000)
            return True
        except Exception as e:
            logger.debug(f"Next page error: {e}")
            return False

    # ── Utilities ─────────────────────────────────────────────────────────────

    def _goto(self, url: str):
        self.page.goto(url, wait_until="domcontentloaded", timeout=20000)
        self.page.wait_for_load_state("networkidle", timeout=15000)

    def _find_one(self, selectors: List[str], timeout: int = 3000):
        for sel in selectors:
            try:
                el = self.page.wait_for_selector(sel, timeout=timeout)
                if el and el.is_visible():
                    return el
            except Exception:
                continue
        return None

    def _find_all(self, selectors: List[str]) -> list:
        for sel in selectors:
            try:
                els = self.page.query_selector_all(sel)
                if els:
                    return els
            except Exception:
                continue
        return []

    def _text_from(self, parent, selectors: List[str]) -> str:
        for sel in selectors:
            try:
                el = parent.query_selector(sel)
                if el:
                    text = el.inner_text().strip()
                    if text:
                        return text
            except Exception:
                continue
        return ""
