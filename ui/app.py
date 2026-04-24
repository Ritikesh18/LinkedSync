"""
LinkedIn Automation Tool — Main UI
Tkinter + ttk desktop application with 5 tabs.
"""
import json
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

# ── Path fix so imports work from any CWD ─────────────────────────────────────
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.browser_manager import BrowserManager
from core.linkedin_auth import LinkedInAuth
from core.linkedin_connect import CaptchaException, InviteLimitException, LinkedInConnect
from core.linkedin_search import LinkedInSearch
from database.db_manager import DBManager
from utils.human_behavior import HumanBehavior
from utils.logger import setup_logger
from utils.rate_limiter import RateLimiter

CONFIG_PATH = os.path.join(ROOT, "config.json")
CREDS_PATH = os.path.join(ROOT, ".credentials")

logger = setup_logger()

# ── Colours / fonts ────────────────────────────────────────────────────────────
C_BG = "#f0f4f8"
C_HEADER = "#0a66c2"      # LinkedIn blue
C_WHITE = "#ffffff"
C_GREEN = "#057642"
C_RED = "#cc1016"
C_ORANGE = "#e16b16"
FONT_TITLE = ("Segoe UI", 15, "bold")
FONT_HEADER = ("Segoe UI", 11, "bold")
FONT_BODY = ("Segoe UI", 10)
FONT_MONO = ("Consolas", 9)


def _load_config() -> dict:
    defaults = {
        "daily_limit": 20,
        "min_delay_seconds": 10,
        "max_delay_seconds": 25,
        "default_message": (
            "Hi {name}, I came across your profile and would love to "
            "connect and grow our professional network."
        ),
        "headless": False,
        "browser_data_dir": "browser_data",
        "db_path": "linkedin_tool.db",
        "log_dir": "logs",
    }
    try:
        with open(CONFIG_PATH, "r") as f:
            saved = json.load(f)
        defaults.update(saved)
    except Exception:
        pass
    return defaults


def _save_config(cfg: dict):
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=4)


class LinkedInApp:
    # ── Init ──────────────────────────────────────────────────────────────────

    def __init__(self):
        self.cfg = _load_config()
        self.q: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self.search_results: list = []
        self.selected_urls: set = set()
        self.logged_in_name: str = ""

        # Browser / automation objects (created when browser launches)
        self.browser_mgr: BrowserManager = None
        self.auth: LinkedInAuth = None
        self.db: DBManager = None
        self.rate_limiter: RateLimiter = None

        self.root = tk.Tk()
        self.root.title("LinkedIn Automation Tool")
        self.root.geometry("1000x720")
        self.root.configure(bg=C_BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_style()
        self._build_header()
        self._build_notebook()
        self._start_queue_processor()

    def run(self):
        self.root.mainloop()

    # ── Style ─────────────────────────────────────────────────────────────────

    def _build_style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("TFrame", background=C_BG)
        s.configure("TLabel", background=C_BG, font=FONT_BODY)
        s.configure("TLabelframe", background=C_BG, font=FONT_BODY)
        s.configure("TLabelframe.Label", background=C_BG, font=FONT_HEADER)
        s.configure("TNotebook", background=C_BG, tabmargins=[2, 5, 2, 0])
        s.configure("TNotebook.Tab", font=FONT_HEADER, padding=[14, 6])
        s.configure("Treeview", font=FONT_BODY, rowheight=22)
        s.configure("Treeview.Heading", font=FONT_HEADER)
        s.configure("Blue.TButton",
                    font=("Segoe UI", 10, "bold"),
                    foreground=C_WHITE, background=C_HEADER,
                    padding=[10, 5])
        s.configure("Green.TButton",
                    font=("Segoe UI", 10, "bold"),
                    foreground=C_WHITE, background=C_GREEN,
                    padding=[12, 6])
        s.configure("Red.TButton",
                    font=("Segoe UI", 10, "bold"),
                    foreground=C_WHITE, background=C_RED,
                    padding=[10, 5])
        s.configure("TProgressbar", troughcolor="#dde3ea",
                    background=C_HEADER, thickness=12)

    # ── Header bar ────────────────────────────────────────────────────────────

    def _build_header(self):
        hdr = tk.Frame(self.root, bg=C_HEADER, height=50)
        hdr.pack(fill="x")
        tk.Label(hdr, text="  LinkedIn Automation Tool",
                 bg=C_HEADER, fg=C_WHITE,
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=10, pady=8)
        self._conn_label = tk.Label(hdr, text="● Not connected",
                                    bg=C_HEADER, fg="#f5a623",
                                    font=("Segoe UI", 10))
        self._conn_label.pack(side="right", padx=16)

    # ── Notebook ──────────────────────────────────────────────────────────────

    def _build_notebook(self):
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)

        tabs = [
            ("  Login  ", self._build_login_tab),
            ("  Search  ", self._build_search_tab),
            ("  Results  ", self._build_results_tab),
            ("  History  ", self._build_history_tab),
            ("  Settings  ", self._build_settings_tab),
        ]
        for label, builder in tabs:
            frame = ttk.Frame(self.nb)
            self.nb.add(frame, text=label)
            builder(frame)

        # Bottom status bar
        self._status_var = tk.StringVar(value="Ready.")
        sb = ttk.Label(self.root, textvariable=self._status_var,
                       relief="sunken", anchor="w", font=FONT_MONO)
        sb.pack(fill="x", padx=8, pady=(0, 4))

    # =========================================================================
    # TAB 1 — LOGIN
    # =========================================================================

    def _build_login_tab(self, f: ttk.Frame):
        inner = ttk.Frame(f)
        inner.pack(expand=True, pady=20)

        ttk.Label(inner, text="Step 1 — Connect your LinkedIn account",
                  font=FONT_TITLE).grid(row=0, column=0, columnspan=2, pady=(0, 16))

        form = ttk.LabelFrame(inner, text="Credentials (optional — for auto-login)", padding=16)
        form.grid(row=1, column=0, columnspan=2, sticky="ew", padx=4)

        ttk.Label(form, text="Email:").grid(row=0, column=0, sticky="w", pady=6)
        self._email_var = tk.StringVar()
        ttk.Entry(form, textvariable=self._email_var, width=38).grid(
            row=0, column=1, pady=6, padx=10)

        ttk.Label(form, text="Password:").grid(row=1, column=0, sticky="w", pady=6)
        self._pw_var = tk.StringVar()
        ttk.Entry(form, textvariable=self._pw_var, show="*", width=38).grid(
            row=1, column=1, pady=6, padx=10)

        self._load_credentials()

        # Buttons
        bf = ttk.Frame(inner)
        bf.grid(row=2, column=0, columnspan=2, pady=16)

        ttk.Button(bf, text="Launch Browser (Auto-Login)",
                   style="Blue.TButton",
                   command=self._auto_login_clicked).pack(side="left", padx=6)
        ttk.Button(bf, text="Open Browser (Manual Login)",
                   command=self._manual_login_clicked).pack(side="left", padx=6)

        self._login_status_var = tk.StringVar(value="")
        self._login_status_lbl = ttk.Label(inner, textvariable=self._login_status_var,
                                            font=FONT_BODY)
        self._login_status_lbl.grid(row=3, column=0, columnspan=2, pady=6)

        # Warning
        warn = ttk.LabelFrame(inner, text="Important Notice", padding=10)
        warn.grid(row=4, column=0, columnspan=2, sticky="ew", padx=4, pady=12)
        ttk.Label(warn,
                  text=(
                      "This tool automates LinkedIn actions which may violate LinkedIn's Terms "
                      "of Service.\n"
                      "Use responsibly. Daily limits are enforced to protect your account.\n"
                      "The tool uses a persistent browser session — you only need to log in once."
                  ),
                  foreground=C_RED, wraplength=580, justify="center").pack()

    def _auto_login_clicked(self):
        email = self._email_var.get().strip()
        pw = self._pw_var.get().strip()
        if not email or not pw:
            messagebox.showwarning("Missing credentials",
                                   "Please enter email and password for auto-login.")
            return
        self._save_credentials(email, pw)
        self._login_status_var.set("Launching browser…")
        threading.Thread(target=self._do_auto_login,
                         args=(email, pw), daemon=True).start()

    def _manual_login_clicked(self):
        self._login_status_var.set("Launching browser — please log in manually…")
        threading.Thread(target=self._do_manual_login, daemon=True).start()

    def _do_auto_login(self, email: str, pw: str):
        try:
            self._init_browser()
            self.q.put({"t": "login_status", "msg": "Attempting auto-login…"})
            ok = self.auth.auto_login(email, pw)
            if ok:
                name = self.auth.get_profile_name()
                self.q.put({"t": "login_ok", "name": name})
            else:
                self.q.put({"t": "login_fail",
                             "msg": "Auto-login failed. Try manual login."})
        except Exception as e:
            self.q.put({"t": "login_fail", "msg": str(e)})

    def _do_manual_login(self):
        try:
            self._init_browser()
            page = self.browser_mgr.page
            # Check if already logged in
            if self.auth.is_logged_in():
                name = self.auth.get_profile_name()
                self.q.put({"t": "login_ok", "name": name})
                return
            self.auth.navigate_to_login()
            self.q.put({"t": "login_status", "msg": "Please log in in the browser window…"})
            ok = self.auth.wait_for_manual_login(
                timeout_seconds=300,
                progress_callback=lambda m: self.q.put({"t": "login_status", "msg": m}),
            )
            if ok:
                name = self.auth.get_profile_name()
                self.q.put({"t": "login_ok", "name": name})
            else:
                self.q.put({"t": "login_fail", "msg": "Login timed out."})
        except Exception as e:
            self.q.put({"t": "login_fail", "msg": str(e)})

    def _init_browser(self):
        if self.browser_mgr and self.browser_mgr.page:
            return  # Already open
        data_dir = os.path.join(ROOT, self.cfg["browser_data_dir"])
        db_path = os.path.join(ROOT, self.cfg["db_path"])
        self.db = DBManager(db_path)
        self.rate_limiter = RateLimiter(self.db, self.cfg["daily_limit"])
        self.browser_mgr = BrowserManager(data_dir, headless=False)
        self.browser_mgr.start()
        self.auth = LinkedInAuth(self.browser_mgr.page)

    # =========================================================================
    # TAB 2 — SEARCH
    # =========================================================================

    def _build_search_tab(self, f: ttk.Frame):
        ttk.Label(f, text="Step 2 — Search for People",
                  font=FONT_TITLE).pack(pady=(16, 8))

        form = ttk.LabelFrame(f, text="Search Parameters", padding=14)
        form.pack(padx=30, fill="x")

        ttk.Label(form, text="Job Title: *").grid(row=0, column=0, sticky="w", pady=7)
        self._title_var = tk.StringVar()
        ttk.Entry(form, textvariable=self._title_var, width=36).grid(
            row=0, column=1, pady=7, padx=10, sticky="w")

        ttk.Label(form, text="Location:").grid(row=1, column=0, sticky="w", pady=7)
        self._loc_var = tk.StringVar()
        ttk.Entry(form, textvariable=self._loc_var, width=36).grid(
            row=1, column=1, pady=7, padx=10, sticky="w")
        ttk.Label(form, text="e.g. India, Mumbai", foreground="gray").grid(
            row=1, column=2, sticky="w")

        ttk.Label(form, text="Industry:").grid(row=2, column=0, sticky="w", pady=7)
        self._industry_var = tk.StringVar()
        ttk.Entry(form, textvariable=self._industry_var, width=36).grid(
            row=2, column=1, pady=7, padx=10, sticky="w")
        ttk.Label(form, text="e.g. Marketing, FMCG", foreground="gray").grid(
            row=2, column=2, sticky="w")

        ttk.Label(form, text="Max Results:").grid(row=3, column=0, sticky="w", pady=7)
        self._max_results_var = tk.IntVar(value=50)
        ttk.Spinbox(form, from_=10, to=200,
                    textvariable=self._max_results_var, width=8).grid(
            row=3, column=1, pady=7, padx=10, sticky="w")

        # Button row
        bf = ttk.Frame(f)
        bf.pack(pady=12)
        self._search_btn = ttk.Button(bf, text="Search LinkedIn",
                                       style="Blue.TButton",
                                       command=self._start_search)
        self._search_btn.pack(side="left", padx=5)
        self._search_stop_btn = ttk.Button(bf, text="Stop",
                                            command=self._stop_search,
                                            state="disabled")
        self._search_stop_btn.pack(side="left", padx=5)

        self._search_progress_var = tk.StringVar(value="")
        ttk.Label(f, textvariable=self._search_progress_var).pack()
        self._search_bar = ttk.Progressbar(f, length=500, mode="determinate")
        self._search_bar.pack(pady=4)

        log_frame = ttk.LabelFrame(f, text="Search Log", padding=4)
        log_frame.pack(padx=20, fill="both", expand=True, pady=8)
        self._search_log = scrolledtext.ScrolledText(
            log_frame, height=8, font=FONT_MONO, state="disabled",
            bg="#1e1e1e", fg="#d4d4d4")
        self._search_log.pack(fill="both", expand=True)

    def _start_search(self):
        if not self._ensure_logged_in():
            return
        title = self._title_var.get().strip()
        if not title:
            messagebox.showwarning("Missing field", "Please enter a Job Title.")
            return
        self._search_btn.configure(state="disabled")
        self._search_stop_btn.configure(state="normal")
        self.stop_event.clear()
        self.search_results.clear()
        self.selected_urls.clear()
        self._search_bar["value"] = 0
        self._search_progress_var.set("")
        self._clear_log(self._search_log)
        self._append_log(self._search_log, f"Searching for: {title}")

        threading.Thread(target=self._do_search, daemon=True).start()

    def _do_search(self):
        try:
            human = HumanBehavior(
                self.cfg["min_delay_seconds"],
                self.cfg["max_delay_seconds"],
            )
            searcher = LinkedInSearch(
                self.browser_mgr.page, human, self.stop_event
            )

            def on_progress(current, total, name):
                self.q.put({
                    "t": "search_progress",
                    "current": current, "total": total, "name": name,
                })

            results = searcher.search_people(
                keywords=self._title_var.get().strip(),
                location=self._loc_var.get().strip(),
                industry=self._industry_var.get().strip(),
                max_results=self._max_results_var.get(),
                progress_cb=on_progress,
            )
            self.search_results = results
            self.q.put({"t": "search_done", "count": len(results)})
        except Exception as e:
            self.q.put({"t": "search_error", "msg": str(e)})

    def _stop_search(self):
        self.stop_event.set()
        self._search_stop_btn.configure(state="disabled")
        self._status_var.set("Stopping search…")

    # =========================================================================
    # TAB 3 — RESULTS
    # =========================================================================

    def _build_results_tab(self, f: ttk.Frame):
        # Header
        hf = ttk.Frame(f)
        hf.pack(fill="x", padx=16, pady=(12, 4))
        self._results_count_var = tk.StringVar(value="No results yet — run a search first.")
        ttk.Label(hf, textvariable=self._results_count_var,
                  font=FONT_HEADER).pack(side="left")
        ttk.Button(hf, text="Select All",
                   command=self._select_all).pack(side="right", padx=3)
        ttk.Button(hf, text="Deselect All",
                   command=self._deselect_all).pack(side="right", padx=3)

        # Treeview
        tree_frame = ttk.Frame(f)
        tree_frame.pack(fill="both", expand=True, padx=16)

        cols = ("sel", "name", "headline", "company", "status")
        self._tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=14)
        self._tree.heading("sel", text="✓")
        self._tree.heading("name", text="Name")
        self._tree.heading("headline", text="Title / Headline")
        self._tree.heading("company", text="Company")
        self._tree.heading("status", text="Status")
        self._tree.column("sel", width=36, anchor="center")
        self._tree.column("name", width=190)
        self._tree.column("headline", width=280)
        self._tree.column("company", width=200)
        self._tree.column("status", width=90, anchor="center")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self._tree.bind("<Button-1>", self._toggle_row_selection)

        # Row tags for status colours
        self._tree.tag_configure("sent", foreground=C_GREEN)
        self._tree.tag_configure("failed", foreground=C_RED)
        self._tree.tag_configure("skipped", foreground=C_ORANGE)
        self._tree.tag_configure("selected", background="#dbeafe")

        # Message
        msg_f = ttk.LabelFrame(f, text="Connection Message (leave blank = no note)", padding=8)
        msg_f.pack(fill="x", padx=16, pady=6)
        self._msg_var = tk.StringVar(value=self.cfg.get("default_message", ""))
        msg_entry = ttk.Entry(msg_f, textvariable=self._msg_var, width=90)
        msg_entry.pack(fill="x")
        ttk.Label(msg_f,
                  text="Use {name} for first name. Max 300 characters.",
                  foreground="gray").pack(anchor="w")

        # Send controls
        sf = ttk.Frame(f)
        sf.pack(fill="x", padx=16, pady=4)

        self._daily_var = tk.StringVar(value="")
        ttk.Label(sf, textvariable=self._daily_var, foreground=C_HEADER,
                  font=FONT_BODY).pack(anchor="w")

        self._send_progress_var = tk.StringVar(value="")
        ttk.Label(sf, textvariable=self._send_progress_var).pack(anchor="w")
        self._send_bar = ttk.Progressbar(sf, length=500, mode="determinate")
        self._send_bar.pack(pady=3, anchor="w")

        bf = ttk.Frame(sf)
        bf.pack(pady=6)
        self._send_btn = ttk.Button(
            bf, text="YES — Send Connection Requests",
            style="Green.TButton", command=self._start_sending)
        self._send_btn.pack(side="left", padx=6)
        self._stop_send_btn = ttk.Button(
            bf, text="Stop", style="Red.TButton",
            command=self._stop_sending, state="disabled")
        self._stop_send_btn.pack(side="left", padx=6)

    def _populate_results(self):
        self._tree.delete(*self._tree.get_children())
        self.selected_urls = set(p["profile_url"] for p in self.search_results)
        for p in self.search_results:
            self._tree.insert("", "end",
                              iid=p["profile_url"],
                              values=("✓", p["name"], p["headline"],
                                      p["company"], p["status"]),
                              tags=("selected",))
        n = len(self.search_results)
        self._results_count_var.set(f"Found {n} people — all selected")
        self._update_daily_label()

    def _toggle_row_selection(self, event):
        item = self._tree.identify_row(event.y)
        if not item:
            return
        if item in self.selected_urls:
            self.selected_urls.discard(item)
            self._tree.item(item, values=(
                " ", *self._tree.item(item, "values")[1:]), tags=())
        else:
            self.selected_urls.add(item)
            self._tree.item(item, values=(
                "✓", *self._tree.item(item, "values")[1:]), tags=("selected",))
        self._results_count_var.set(
            f"Found {len(self.search_results)} people — "
            f"{len(self.selected_urls)} selected")

    def _select_all(self):
        self.selected_urls = set(p["profile_url"] for p in self.search_results)
        for p in self.search_results:
            url = p["profile_url"]
            vals = self._tree.item(url, "values")
            if vals:
                self._tree.item(url, values=("✓", *vals[1:]), tags=("selected",))
        self._results_count_var.set(
            f"Found {len(self.search_results)} people — all selected")

    def _deselect_all(self):
        self.selected_urls.clear()
        for p in self.search_results:
            url = p["profile_url"]
            vals = self._tree.item(url, "values")
            if vals:
                self._tree.item(url, values=(" ", *vals[1:]), tags=())
        self._results_count_var.set(
            f"Found {len(self.search_results)} people — none selected")

    def _start_sending(self):
        if not self._ensure_logged_in():
            return
        if not self.selected_urls:
            messagebox.showwarning("Nothing selected",
                                   "Please select at least one person.")
            return

        selected = [p for p in self.search_results
                    if p["profile_url"] in self.selected_urls]
        n = len(selected)
        remaining = self.rate_limiter.get_remaining()

        if remaining <= 0:
            messagebox.showwarning("Daily limit reached",
                                   "You've used all your connection requests for today. "
                                   "Try again tomorrow.")
            return

        if n > remaining:
            if not messagebox.askyesno(
                "Limit warning",
                f"You've selected {n} people but only {remaining} requests remain today.\n"
                f"Send to the first {remaining}?"
            ):
                return
            selected = selected[:remaining]

        confirm = messagebox.askyesno(
            "Confirm",
            f"Send connection requests to {len(selected)} people?\n"
            f"Message: {'(custom note)' if self._msg_var.get().strip() else '(no note)'}\n\n"
            "This will open each person's LinkedIn profile."
        )
        if not confirm:
            return

        self.stop_event.clear()
        self._send_btn.configure(state="disabled")
        self._stop_send_btn.configure(state="normal")
        self._send_bar["value"] = 0
        self._send_bar["maximum"] = len(selected)

        threading.Thread(
            target=self._do_sending,
            args=(selected, self._msg_var.get()),
            daemon=True
        ).start()

    def _do_sending(self, people: list, message: str):
        try:
            human = HumanBehavior(
                self.cfg["min_delay_seconds"],
                self.cfg["max_delay_seconds"],
            )
            connector = LinkedInConnect(
                self.browser_mgr.page, human,
                self.rate_limiter, self.db,
                self.stop_event,
            )

            def on_progress(idx, total, name, status):
                self.q.put({
                    "t": "send_progress",
                    "idx": idx, "total": total,
                    "name": name, "status": status,
                })

            def on_status(msg):
                self.q.put({"t": "status", "msg": msg})

            results = connector.send_requests(
                people=people,
                message_template=message,
                progress_cb=on_progress,
                status_cb=on_status,
            )
            self.q.put({"t": "send_done", "results": results})
        except CaptchaException:
            self.q.put({"t": "captcha"})
        except InviteLimitException:
            self.q.put({"t": "invite_limit"})
        except Exception as e:
            self.q.put({"t": "send_error", "msg": str(e)})

    def _stop_sending(self):
        self.stop_event.set()
        self._stop_send_btn.configure(state="disabled")
        self._status_var.set("Stopping… (finishing current request)")

    # =========================================================================
    # TAB 4 — HISTORY
    # =========================================================================

    def _build_history_tab(self, f: ttk.Frame):
        ttk.Label(f, text="Connection History", font=FONT_TITLE).pack(pady=(16, 8))

        hf = ttk.Frame(f)
        hf.pack(fill="both", expand=True, padx=16)

        cols = ("name", "headline", "company", "status", "date")
        self._hist_tree = ttk.Treeview(hf, columns=cols, show="headings", height=18)
        self._hist_tree.heading("name", text="Name")
        self._hist_tree.heading("headline", text="Headline")
        self._hist_tree.heading("company", text="Company")
        self._hist_tree.heading("status", text="Status")
        self._hist_tree.heading("date", text="Date")
        self._hist_tree.column("name", width=180)
        self._hist_tree.column("headline", width=260)
        self._hist_tree.column("company", width=170)
        self._hist_tree.column("status", width=80, anchor="center")
        self._hist_tree.column("date", width=145)
        self._hist_tree.tag_configure("sent", foreground=C_GREEN)
        self._hist_tree.tag_configure("failed", foreground=C_RED)

        vsb = ttk.Scrollbar(hf, orient="vertical", command=self._hist_tree.yview)
        self._hist_tree.configure(yscrollcommand=vsb.set)
        self._hist_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        ttk.Button(f, text="Refresh History",
                   command=self._refresh_history).pack(pady=8)

    def _refresh_history(self):
        if not self.db:
            messagebox.showinfo("Not connected",
                                "Launch the browser first to initialize the database.")
            return
        self._hist_tree.delete(*self._hist_tree.get_children())
        for row in self.db.get_all_contacts():
            name, headline, company, status, dt = row
            tag = status if status in ("sent", "failed") else ""
            self._hist_tree.insert("", "end",
                                   values=(name, headline, company, status, dt),
                                   tags=(tag,))

    # =========================================================================
    # TAB 5 — SETTINGS
    # =========================================================================

    def _build_settings_tab(self, f: ttk.Frame):
        ttk.Label(f, text="Settings", font=FONT_TITLE).pack(pady=(16, 8))

        frm = ttk.LabelFrame(f, text="Rate Limiting", padding=16)
        frm.pack(padx=40, fill="x", pady=6)

        ttk.Label(frm, text="Daily connection limit:").grid(
            row=0, column=0, sticky="w", pady=8)
        self._dlimit_var = tk.IntVar(value=self.cfg["daily_limit"])
        ttk.Spinbox(frm, from_=5, to=80,
                    textvariable=self._dlimit_var, width=8).grid(
            row=0, column=1, pady=8, padx=10, sticky="w")
        ttk.Label(frm, text="(Recommended: 20–30/day)", foreground="gray").grid(
            row=0, column=2, sticky="w")

        ttk.Label(frm, text="Delay min (seconds):").grid(
            row=1, column=0, sticky="w", pady=8)
        self._dmin_var = tk.IntVar(value=self.cfg["min_delay_seconds"])
        ttk.Spinbox(frm, from_=5, to=60,
                    textvariable=self._dmin_var, width=8).grid(
            row=1, column=1, pady=8, padx=10, sticky="w")

        ttk.Label(frm, text="Delay max (seconds):").grid(
            row=2, column=0, sticky="w", pady=8)
        self._dmax_var = tk.IntVar(value=self.cfg["max_delay_seconds"])
        ttk.Spinbox(frm, from_=10, to=120,
                    textvariable=self._dmax_var, width=8).grid(
            row=2, column=1, pady=8, padx=10, sticky="w")

        msg_f = ttk.LabelFrame(f, text="Default Connection Message", padding=14)
        msg_f.pack(padx=40, fill="x", pady=6)
        self._defmsg_var = tk.StringVar(value=self.cfg.get("default_message", ""))
        ttk.Entry(msg_f, textvariable=self._defmsg_var, width=80).pack(fill="x")
        ttk.Label(msg_f,
                  text="Use {name} for first name. Max 300 chars.",
                  foreground="gray").pack(anchor="w")

        ttk.Button(f, text="Save Settings", style="Blue.TButton",
                   command=self._save_settings).pack(pady=14)

        self._settings_saved_var = tk.StringVar(value="")
        ttk.Label(f, textvariable=self._settings_saved_var,
                  foreground=C_GREEN).pack()

    def _save_settings(self):
        self.cfg["daily_limit"] = self._dlimit_var.get()
        self.cfg["min_delay_seconds"] = self._dmin_var.get()
        self.cfg["max_delay_seconds"] = self._dmax_var.get()
        self.cfg["default_message"] = self._defmsg_var.get()
        _save_config(self.cfg)
        if self.rate_limiter:
            self.rate_limiter.daily_limit = self.cfg["daily_limit"]
        self._msg_var.set(self.cfg["default_message"])
        self._settings_saved_var.set("Settings saved.")
        self.root.after(3000, lambda: self._settings_saved_var.set(""))

    # =========================================================================
    # QUEUE PROCESSOR
    # =========================================================================

    def _start_queue_processor(self):
        self.root.after(100, self._process_queue)

    def _process_queue(self):
        try:
            while True:
                msg = self.q.get_nowait()
                self._handle_msg(msg)
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self._process_queue)

    def _handle_msg(self, msg: dict):
        t = msg["t"]

        if t == "login_status":
            self._login_status_var.set(msg["msg"])
            self._status_var.set(msg["msg"])

        elif t == "login_ok":
            name = msg["name"]
            self.logged_in_name = name
            self._login_status_var.set(f"Connected as: {name}")
            self._conn_label.configure(text=f"● {name}", fg="#2ecc71")
            self._status_var.set(f"Logged in as {name}")
            self._update_daily_label()

        elif t == "login_fail":
            self._login_status_var.set(f"Login failed: {msg['msg']}")
            self._status_var.set("Login failed.")

        elif t == "search_progress":
            current, total, name = msg["current"], msg["total"], msg["name"]
            self._search_bar["maximum"] = total
            self._search_bar["value"] = current
            self._search_progress_var.set(
                f"Found {current}/{total} people…  Last: {name}")
            self._append_log(self._search_log, f"[{current}] {name}")

        elif t == "search_done":
            n = msg["count"]
            self._search_progress_var.set(f"Search complete — {n} people found.")
            self._search_bar["value"] = n
            self._search_btn.configure(state="normal")
            self._search_stop_btn.configure(state="disabled")
            self._status_var.set(f"Search done: {n} results. Go to Results tab.")
            self._populate_results()
            self.nb.select(2)  # Switch to Results tab

        elif t == "search_error":
            self._append_log(self._search_log, f"ERROR: {msg['msg']}")
            self._search_btn.configure(state="normal")
            self._search_stop_btn.configure(state="disabled")
            self._status_var.set(f"Search error: {msg['msg']}")

        elif t == "send_progress":
            idx, total = msg["idx"], msg["total"]
            name, status = msg["name"], msg["status"]
            self._send_bar["maximum"] = total
            self._send_bar["value"] = idx
            self._send_progress_var.set(
                f"Processed {idx}/{total} — {name}: {status}")
            self._status_var.set(f"Sending… {idx}/{total}")
            # Update tree row status
            url = next(
                (p["profile_url"] for p in self.search_results if p["name"] == name), None
            )
            if url and self._tree.exists(url):
                vals = self._tree.item(url, "values")
                self._tree.item(url, values=(*vals[:-1], status),
                                tags=(status,))
            self._update_daily_label()

        elif t == "send_done":
            res = msg["results"]
            self._send_btn.configure(state="normal")
            self._stop_send_btn.configure(state="disabled")
            summary = (
                f"Done! Sent: {res['sent']}  "
                f"Skipped: {res['skipped']}  "
                f"Failed: {res['failed']}"
                + ("  (Stopped)" if res.get("stopped") else "")
            )
            self._send_progress_var.set(summary)
            self._status_var.set(summary)
            messagebox.showinfo("Sending complete", summary)
            self._update_daily_label()

        elif t == "send_error":
            self._send_btn.configure(state="normal")
            self._stop_send_btn.configure(state="disabled")
            self._status_var.set(f"Send error: {msg['msg']}")
            messagebox.showerror("Error", msg["msg"])

        elif t == "captcha":
            self._send_btn.configure(state="normal")
            self._stop_send_btn.configure(state="disabled")
            self._status_var.set("CAPTCHA detected — sending paused.")
            messagebox.showwarning(
                "CAPTCHA Detected",
                "LinkedIn showed a CAPTCHA challenge.\n"
                "Please solve it in the browser window, then restart sending."
            )

        elif t == "invite_limit":
            self._send_btn.configure(state="normal")
            self._stop_send_btn.configure(state="disabled")
            self._status_var.set("LinkedIn weekly invite limit reached.")
            messagebox.showwarning(
                "Weekly Limit Reached",
                "LinkedIn has reached your weekly invitation limit.\n"
                "Wait a few days before sending more requests."
            )

        elif t == "status":
            self._status_var.set(msg["msg"])

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _ensure_logged_in(self) -> bool:
        if self.browser_mgr and self.auth and self.logged_in_name:
            return True
        messagebox.showinfo(
            "Not logged in",
            "Please go to the Login tab and connect your LinkedIn account first."
        )
        self.nb.select(0)
        return False

    def _update_daily_label(self):
        if self.rate_limiter:
            used = self.rate_limiter.get_used_today()
            limit = self.rate_limiter.daily_limit
            self._daily_var.set(
                f"Daily limit: {used}/{limit} used today  |  "
                f"{self.rate_limiter.get_remaining()} remaining"
            )

    def _append_log(self, widget: scrolledtext.ScrolledText, text: str):
        widget.configure(state="normal")
        widget.insert("end", text + "\n")
        widget.see("end")
        widget.configure(state="disabled")

    def _clear_log(self, widget: scrolledtext.ScrolledText):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.configure(state="disabled")

    def _load_credentials(self):
        try:
            if os.path.exists(CREDS_PATH):
                with open(CREDS_PATH, "r") as f:
                    data = json.load(f)
                self._email_var.set(data.get("email", ""))
                self._pw_var.set(data.get("password", ""))
        except Exception:
            pass

    def _save_credentials(self, email: str, pw: str):
        with open(CREDS_PATH, "w") as f:
            json.dump({"email": email, "password": pw}, f)

    def _on_close(self):
        if self.browser_mgr:
            try:
                self.browser_mgr.stop()
            except Exception:
                pass
        self.root.destroy()
