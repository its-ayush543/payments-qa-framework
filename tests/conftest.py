"""Shared fixtures.

- `app` / `client` / `db`: a fresh service with a fresh in-memory database per test,
  so API and DB tests never depend on each other's data.
- `live_server` / `base_url`: the same service running in a background uvicorn
  thread, for the Playwright UI tests. The database is reset before each UI test.
"""
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


@pytest.fixture
def app():
    return create_app(":memory:")


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db(app):
    return app.state.db


@pytest.fixture
def pay(client):
    """Helper: POST a payment with a unique idempotency key unless one is given."""
    counter = {"n": 0}

    def _pay(from_account="ACC-1001", to_account="ACC-1002", amount_paise=10_000, method="EFT", key=None):
        counter["n"] += 1
        headers = {"Idempotency-Key": key or f"test-key-{counter['n']}"}
        body = {
            "from_account": from_account,
            "to_account": to_account,
            "amount_paise": amount_paise,
            "method": method,
        }
        return client.post("/payments", json=body, headers=headers)

    return _pay


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def live_server():
    port = _free_port()
    server_app = create_app(":memory:")
    server = uvicorn.Server(uvicorn.Config(server_app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            if httpx.get(f"{url}/health").status_code == 200:
                break
        except httpx.TransportError:
            time.sleep(0.1)
    else:
        raise RuntimeError("live server did not start")
    yield {"url": url, "app": server_app}
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="session")
def base_url(live_server):
    """Overrides pytest-playwright's base_url so page.goto("/") hits the live server."""
    return live_server["url"]


@pytest.fixture
def fresh_live_db(live_server):
    init_db(live_server["app"].state.db)
    return live_server["app"].state.db
