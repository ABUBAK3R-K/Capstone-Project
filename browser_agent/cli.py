"""
CLI tool for running Browser Use Cloud tasks from the terminal.

Usage:
  python -m browser_agent.cli "Find the top story on Hacker News"
  python -m browser_agent.cli --model bu-fast "Detailed market research on..."
  python -m browser_agent.cli --status
"""

import argparse
import sys
from .client import BrowserUseAgent, get_account_status


def main():
    parser = argparse.ArgumentParser(description="CityGuide Browser Use Cloud CLI")
    parser.add_argument("task", nargs="?", help="Natural language browsing task to execute")
    parser.add_argument(
        "--model",
        default="bu-ultrafast",
        choices=["bu-ultrafast", "bu-fast", "bu-4.0"],
        help="Model preset (default: bu-ultrafast)",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Check account credit balance and concurrency limits",
    )

    args = parser.parse_args()

    if args.status:
        try:
            info = get_account_status()
            print("\n=== Browser Use Cloud Account ===")
            print(f"Project:     {info.get('name')} ({info.get('projectId')})")
            print(f"Credits:     ${info.get('totalCreditsBalanceUsd', 0):.2f} USD")
            print(f"Concurrent:  {info.get('activeSessionCount', 0)} / {info.get('concurrentSessionLimit', 0)} active")
            print("=================================\n")
            return
        except Exception as e:
            print(f"Error fetching account status: {e}", file=sys.stderr)
            sys.exit(1)

    if not args.task:
        parser.print_help()
        sys.exit(1)

    print(f"\n[Browser Use] Model: {args.model}")
    print(f"[Browser Use] Task:  {args.task}\n")
    print("Launching agent run on Browser Use Cloud...")

    agent = BrowserUseAgent()
    try:
        result = agent.run_task(task=args.task, model=args.model, wait=True)
        print("\n--- Result ---")
        print(result.result if hasattr(result, "result") else result)
        print("--------------\n")
    except Exception as e:
        print(f"Agent execution failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
