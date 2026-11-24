"""
Browser Use Cloud Integration for CityGuide.

Provides v4 Agent execution, managed cloud Chromium sessions with stealth proxies,
and safety lifecycle management (clean stopping to prevent runaway billing).
"""

from .client import BrowserUseAgent, get_client, managed_browser

__all__ = ["BrowserUseAgent", "get_client", "managed_browser"]
