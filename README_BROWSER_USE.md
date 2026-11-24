# Browser Use Cloud Integration

This project is integrated with [Browser Use Cloud](https://cloud.browser-use.com) (API v4) for autonomous web agents, stealth cloud browser automation, and automated QA of web surfaces (e.g. the Streamlit Admin Dashboard).

---

## 1. Environment Configuration

The API key is securely loaded from `.env` (which is git-ignored):
```env
BROWSER_USE_API_KEY=bu_...
```

To verify your key and check remaining credit balance and concurrency limits:
```bash
python -m browser_agent.cli --status
```

---

## 2. CLI Usage

Run any natural language web task directly from your terminal:

```bash
# Fast execution with bu-ultrafast (default)
python -m browser_agent.cli "Find the top story on Hacker News and return its title and URL"

# Complex reasoning with bu-fast
python -m browser_agent.cli --model bu-fast "Go to OpenStreetMap and check map coverage for Bhatkal, Karnataka"
```

---

## 3. Python SDK Usage

### A. Autonomous Agent Task (API v4)

```python
from browser_agent import BrowserUseAgent

agent = BrowserUseAgent()
result = agent.run_task(
    task="Navigate to https://example.com and extract the main headline",
    model="bu-ultrafast"
)
print("Result:", result.result)
```

### B. Managed Cloud Browser with Guaranteed Auto-Stop (Playwright over CDP)

```python
from browser_agent import managed_browser
from playwright.sync_api import sync_playwright

# The context manager automatically calls client.browsers.stop(id) on exit
# to prevent runaway cloud billing.
with managed_browser(proxy_country_code="us") as session:
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(session.cdp_url)
        context = browser.contexts[0]
        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://example.com")
        print("Page title:", page.title())
        browser.close()
```

---

## 4. Admin Dashboard QA Automation

When the Streamlit Admin Dashboard is running locally or deployed, run automated QA checks with:

```bash
python -m browser_agent.admin_dashboard_qa https://your-admin-dashboard.streamlit.app
```
