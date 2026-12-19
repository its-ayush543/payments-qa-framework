"""Smoke tests against my deployed apps. Network-dependent, so excluded by default.

Run with:  pytest -m live
"""
import httpx
import pytest

pytestmark = pytest.mark.live

LIVE_APPS = {
    "portfolio": "https://ayush-devx.vercel.app/",
    "interviewedge-ai": "https://interview-edge-v2.vercel.app/",
    "unshuffle": "https://unshuffle-devx.vercel.app/",
}


@pytest.mark.parametrize("url", LIVE_APPS.values(), ids=LIVE_APPS.keys())
def test_live_app_is_up_and_serves_html(url):
    res = httpx.get(url, follow_redirects=True, timeout=20)
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")
    assert "<title>" in res.text.lower()
