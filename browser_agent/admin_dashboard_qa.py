"""
QA Automation script using Browser Use to test web applications, such as
the CityGuide Streamlit Admin Dashboard or deployed endpoints.
"""

from .client import BrowserUseAgent


def run_admin_dashboard_qa(dashboard_url: str):
    """
    Directs a Browser Use Agent to inspect and QA test the Admin Dashboard.
    """
    task = f"""
    Navigate to {dashboard_url}.
    1. Verify that the page loads properly.
    2. Check if the login form or civic reports dashboard is visible.
    3. Look for the status metrics (Total Reports, In Progress, Fixed).
    4. Confirm that the map element or report list renders without errors.
    5. Report a concise summary of page health, UI elements found, and any visible console or UI errors.
    """
    agent = BrowserUseAgent()
    return agent.run_task(task=task, model="bu-fast")


if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
    print(f"Running Browser QA on {url}...")
    res = run_admin_dashboard_qa(url)
    print("QA Report:\n", res.result if hasattr(res, "result") else res)
