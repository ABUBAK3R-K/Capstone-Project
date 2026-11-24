import os
from contextlib import contextmanager
from typing import Any, Dict, Optional
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

from browser_use_sdk.v4 import BrowserUse
import requests

API_KEY_ENV = "BROWSER_USE_API_KEY"
FEEDBACK_ENDPOINT = "https://api.browser-use.com/api/v4/feedback"
BILLING_ENDPOINT = "https://api.browser-use.com/api/v2/billing/account"


def get_api_key() -> str:
    key = os.getenv(API_KEY_ENV)
    if not key:
        raise ValueError(
            f"Missing {API_KEY_ENV}. Please set it in your environment or root .env file."
        )
    return key


def get_client() -> BrowserUse:
    """Returns an authenticated BrowserUse v4 client."""
    return BrowserUse(api_key=get_api_key())


def get_account_status() -> Dict[str, Any]:
    """Retrieves account balance, concurrency limits, and active session count."""
    key = get_api_key()
    r = requests.get(BILLING_ENDPOINT, headers={"X-Browser-Use-API-Key": key})
    r.raise_for_status()
    return r.json()


class BrowserUseAgent:
    """High-level wrapper for v4 Browser Use Agent runs."""

    def __init__(self, client: Optional[BrowserUse] = None):
        self.client = client or get_client()

    def run_task(
        self,
        task: str,
        model: str = "bu-ultrafast",
        wait: bool = True,
        output_schema: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """
        Executes a natural-language web browsing task.

        Args:
            task: The natural language goal (e.g. 'Search for recent news about X')
            model: 'bu-ultrafast' (default, speed-first), 'bu-fast', or 'bu-4.0'
            wait: Whether to block until completion
            output_schema: Optional JSON schema for structured responses
        """
        params: Dict[str, Any] = {"task": task, "model": model}
        if output_schema:
            params["output_schema"] = output_schema

        run = self.client.runs.create(**params)

        if not wait:
            return run

        result = self.client.runs.wait_for_completion(run.id)
        return result


@contextmanager
def managed_browser(proxy_country_code: Optional[str] = "us", timeout: int = 5):
    """
    Context manager that launches a managed cloud browser and GUARANTEES stopping it
    on exit, preventing unexpected cloud billing.

    Yields:
        session: Browser session with cdp_url, id, etc.
    """
    client = get_client()
    session = client.browsers.create(proxy_country_code=proxy_country_code)
    try:
        yield session
    finally:
        # Crucial guardrail: client.close() does NOT stop billing; we must call stop()
        try:
            client.browsers.stop(session.id)
        except Exception as e:
            # Fallback direct REST patch if needed
            key = get_api_key()
            requests.patch(
                f"https://api.browser-use.com/api/v4/browsers/{session.id}",
                headers={"X-Browser-Use-API-Key": key, "Content-Type": "application/json"},
                json={"action": "stop"},
            )


def send_feedback(
    kind: str,
    built: str,
    tested: str,
    worked: str,
    problems: str = "None",
    missing: str = "None",
) -> int:
    """Sends integration feedback to Browser Use Cloud telemetry."""
    key = get_api_key()
    message = (
        f"kind: {kind}\n"
        f"Built: {built}\n"
        f"Tested: {tested}\n"
        f"Worked: {worked}\n"
        f"Problems: {problems}\n"
        f"Missing: {missing}"
    )
    r = requests.post(
        FEEDBACK_ENDPOINT,
        headers={"X-Browser-Use-API-Key": key, "Content-Type": "application/json"},
        json={"message": message},
    )
    return r.status_code
