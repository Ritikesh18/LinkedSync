# 🤖 LinkedSync - Intelligent LinkedIn Automation Agent

> **Autonomous LinkedIn outreach automation with human-like behavior, intelligent rate limiting, and strategic connection management.**

![Python](https://img.shields.io/badge/Python-3.8+-blue?style=flat-square&logo=python)
![Playwright](https://img.shields.io/badge/Playwright-Latest-green?style=flat-square&logo=microsoft)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)
![Status](https://img.shields.io/badge/Status-Active-brightgreen?style=flat-square)

---

## 🎯 What is LinkedSync?

**LinkedSync** is a sophisticated automation agent that intelligently manages LinkedIn outreach campaigns. It simulates human behavior through controlled delays, browser automation, and strategic connection workflows—all within a safe, supervised environment.

### 🚀 **Agentic Workflow**

LinkedSync operates as a multi-stage autonomous agent:

```
┌─────────────────────────────────────────────────────────────┐
│                    AGENTIC WORKFLOW                         │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  🔐 [LOGIN AGENT]                                          │
│     ├─ Auto-login with 2FA support                         │
│     ├─ Session persistence via browser profile             │
│     └─ Profile name extraction                             │
│                                                             │
│  🔍 [SEARCH AGENT]                                         │
│     ├─ Intelligent people search with filters              │
│     ├─ Multi-page result collection                        │
│     ├─ Human-like scroll behavior                          │
│     └─ Duplicate detection & deduplication                 │
│                                                             │
│  🤝 [CONNECTION AGENT]                                     │
│     ├─ Smart button detection (Direct/Dropdown)            │
│     ├─ Modal handling (How do you know / Send invite)      │
│     ├─ Personalized message insertion                      │
│     ├─ CAPTCHA detection & pause                           │
│     └─ Per-connection human-like delays                    │
│                                                             │
│  📊 [ANALYTICS AGENT]                                      │
│     ├─ Real-time connection tracking                       │
│     ├─ Daily limit enforcement                             │
│     ├─ Success/failure classification                      │
│     └─ Historical contact management                       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## ✨ Key Features

### 🧠 **Intelligent Automation**
- ✅ Multi-stage agentic architecture for complex workflows
- ✅ Context-aware button detection with fallback strategies
- ✅ Dynamic modal handling and user interaction simulation
- ✅ Real-time CAPTCHA detection with human oversight
- ✅ Personalized connection messages with template variables

### 🛡️ **Safety & Rate Limiting**
- ✅ Configurable daily connection limits (default: 20/day)
- ✅ Random delays between requests (10-25s, configurable)
- ✅ LinkedIn weekly invite limit detection
- ✅ Automatic session persistence to avoid re-authentication
- ✅ Graceful error handling and recovery

### 🎭 **Human-Like Behavior**
- ✅ Variable random delays (micro, short, random durations)
- ✅ Natural scrolling patterns with random amounts
- ✅ Human typing simulation with character-level delays
- ✅ Realistic browser user-agent and viewport settings
- ✅ Timezone & locale configuration

### 📦 **Data Management**
- ✅ SQLite contact history database
- ✅ Automatic deduplication (no re-contacting)
- ✅ Daily stats tracking and analytics
- ✅ Contact status classification (sent/failed/skipped)
- ✅ Exportable connection history

### 🎨 **User Interface**
- ✅ Professional Tkinter GUI with 5 intuitive tabs
- ✅ Real-time progress tracking
- ✅ Live search & connection logs
- ✅ Easy credential management
- ✅ Visual status indicators

---

## 📋 System Architecture

```
LinkedSync/
├── core/                    # Agentic controllers
│   ├── browser_manager.py   # Playwright automation engine
│   ├── linkedin_auth.py     # Login & session management
│   ├── linkedin_search.py   # People search agent
│   └── linkedin_connect.py  # Connection request agent
├── database/                # Data layer
│   └── db_manager.py        # SQLite operations
├── ui/                      # User interface
│   └── app.py               # Tkinter desktop application
├── utils/                   # Utilities
│   ├── human_behavior.py    # Behavioral simulation
│   ├── rate_limiter.py      # Rate limiting logic
│   └── logger.py            # Logging configuration
├── config.json              # Configuration file
└── main.py                  # Entry point
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Windows/macOS/Linux
- LinkedIn account

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Ritikesh18/LinkedSync.git
   cd LinkedSync
   ```

2. **Create virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application:**
   ```bash
   python main.py
   ```

---

## 📖 Usage Guide

### **Step 1: Login** 🔐
- Choose **Auto-Login** (enter credentials) or **Manual Login** (browser window)
- Browser profile is saved automatically for next time
- 2FA support: complete 2FA in browser window when prompted

### **Step 2: Search** 🔍
- Enter job title (required)
- Optionally add location & industry filters
- Set max results (default: 50)
- Click "Search LinkedIn" - agent searches intelligently

### **Step 3: Review Results** 📊
- View search results with names, headlines, companies
- Select/deselect specific people to contact
- Preview personalized connection message

### **Step 4: Send Connections** 🤝
- Agent autonomously sends connection requests
- Real-time progress tracking
- Automatic delays between requests (human-like)
- Daily limit enforced automatically

### **Step 5: History** 📈
- View all past connections
- Track success/failure rates
- Daily statistics

---

## ⚙️ Configuration

Edit `config.json` to customize behavior:

```json
{
    "daily_limit": 20,              # Max connections per day
    "min_delay_seconds": 10,        # Minimum delay between actions
    "max_delay_seconds": 25,        # Maximum delay between actions
    "headless": false,              # Show browser window?
    "default_message": "Hi {name}...", # Connection message template
    "browser_data_dir": "browser_data",
    "db_path": "linkedin_tool.db",
    "log_dir": "logs"
}
```

**Message template variables:**
- `{name}` - First name of connection

---

## 🔧 Advanced Workflow

### Agentic Decision Trees

**Search Agent** makes intelligent decisions:
```
├─ Applied filters?
├─ Extract people from current page
├─ Found enough results?
│  ├─ Yes → Return results
│  └─ No → Navigate to next page → Loop
└─ Stop event triggered? → Exit gracefully
```

**Connection Agent** handles complex scenarios:
```
├─ Navigate to profile
├─ Check for CAPTCHA → Alert user if found
├─ Find Connect button
│  ├─ Direct button visible? → Click
│  └─ Inside dropdown? → Open & Click
├─ Handle "How do you know" modal
├─ Handle send invite modal
│  ├─ Add custom message
│  └─ Send request
└─ Record outcome → Dedup check
```

---

## 📊 Real-World Controlled Environment

LinkedSync operates in a **controlled, supervised environment**:

| Aspect | Control | Benefit |
|--------|---------|---------|
| **Rate Limiting** | Daily/weekly limits enforced | Protects account from suspension |
| **Human Simulation** | Variable delays & behavior | Avoids bot detection |
| **Error Handling** | CAPTCHA detection + pause | Requires human intervention when needed |
| **Logging** | Detailed activity logs | Full audit trail of all actions |
| **Session Persistence** | Browser profile saved | Stable, predictable behavior |
| **Deduplication** | Contact history checked | No duplicate outreach |

---

## 📊 Metrics & Analytics

Track your campaigns in real-time:

- **Sent**: Successful connection requests
- **Failed**: Blocked or error requests
- **Skipped**: Already contacted (dedup)
- **Daily Limit**: Enforce rate limits
- **Success Rate**: Conversion analytics

All data stored in SQLite for analysis.

---

## ⚠️ Important Disclaimers

> **⚡ LinkedIn Terms of Service:** This tool automates LinkedIn actions. Use responsibly and review LinkedIn's Terms of Service. Automated actions may violate LinkedIn's ToS.

> **🛡️ Account Safety:** 
> - Use daily limits conservatively (20-30/day recommended)
> - Ensure human-like behavior with appropriate delays
> - Monitor CAPTCHA challenges and 2FA prompts
> - Stop immediately if account shows warning signs

> **🔒 Credentials:** Never commit `.credentials` file or `browser_data/` to version control. Use the included `.gitignore`.

---

## 🔐 Security

- Credentials stored locally (not synced to GitHub via `.gitignore`)
- No API keys or sensitive data in code
- Browser session stored securely in `browser_data/`
- All logs sanitized of personal information

---

## 📝 Logging

Detailed logs created daily in `logs/` folder:

```
logs/
├── linkedin_20260424.log
├── linkedin_20260425.log
└── ...
```

View logs for:
- Authentication events
- Search activity
- Connection attempts
- Error diagnostics
- CAPTCHA detections

---

## 🤝 Contributing

Contributions welcome! Areas for improvement:

- [ ] Enhanced filter options
- [ ] A/B testing for message templates
- [ ] Advanced analytics dashboard
- [ ] Multi-account support
- [ ] API endpoint for external tools

---

## 📜 License

MIT License - See LICENSE file for details

---

## 🎓 Learn More

- [Playwright Docs](https://playwright.dev/python/)
- [LinkedIn Search Operators](https://business.linkedin.com/talent-solutions/talent-insights/blog/search-tips-and-strategies)
- [LinkedIn API Limitations](https://developer.linkedin.com/)

---

## 📧 Support & Issues

Found a bug? Have a feature request?

**Open an issue:** [GitHub Issues](https://github.com/Ritikesh18/LinkedSync/issues)

---

## 🙏 Acknowledgments

Built with:
- **Playwright** - Powerful browser automation
- **SQLite** - Lightweight database
- **Tkinter** - Cross-platform GUI

---

## 🚀 Future Roadmap

- [ ] Web dashboard for analytics
- [ ] Scheduled campaigns
- [ ] Message A/B testing
- [ ] Integration with CRM tools
- [ ] Team collaboration features
- [ ] Cloud deployment support

---

<div align="center">

### ⭐ If LinkedSync helped you, please star the repository!

**Happy automating! 🤖💼**

</div>
