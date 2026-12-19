"""API tests for the payments endpoints: happy path, validation, business rules."""
import pytest

pytestmark = pytest.mark.api


def test_health_returns_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_create_payment_returns_201_and_body(pay):
    res = pay(amount_paise=250_000, method="RTGS")
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "COMPLETED"
    assert body["amount_paise"] == 250_000
    assert body["method"] == "RTGS"
    assert isinstance(body["id"], int)


def test_created_payment_can_be_fetched(client, pay):
    payment_id = pay().json()["id"]
    res = client.get(f"/payments/{payment_id}")
    assert res.status_code == 200
    assert res.json()["from_account"] == "ACC-1001"


def test_unknown_payment_returns_404(client):
    assert client.get("/payments/99999").status_code == 404


@pytest.mark.parametrize(
    "field, value",
    [
        ("amount_paise", 0),
        ("amount_paise", -500),
        ("from_account", "1001"),
        ("to_account", "ACC-12"),
        ("method", "UPI"),
    ],
    ids=["zero-amount", "negative-amount", "bad-from-format", "bad-to-format", "unsupported-method"],
)
def test_invalid_input_is_rejected_with_422(pay, field, value):
    kwargs = {field: value}
    res = pay(**kwargs)
    assert res.status_code == 422


def test_missing_idempotency_key_is_rejected(client):
    body = {"from_account": "ACC-1001", "to_account": "ACC-1002", "amount_paise": 100, "method": "EFT"}
    assert client.post("/payments", json=body).status_code == 422


def test_same_account_transfer_is_rejected(pay):
    res = pay(from_account="ACC-1001", to_account="ACC-1001")
    assert res.status_code == 422
    assert res.json()["detail"] == "cannot pay the same account"


def test_insufficient_funds_is_rejected(pay):
    res = pay(from_account="ACC-1003", to_account="ACC-1001", amount_paise=100)
    assert res.status_code == 422
    assert res.json()["detail"] == "insufficient funds"


def test_unknown_account_returns_404(pay):
    res = pay(to_account="ACC-9999")
    assert res.status_code == 404


def test_amount_above_transaction_limit_is_rejected(pay):
    res = pay(amount_paise=20_000_001)
    assert res.status_code == 422
    assert res.json()["detail"] == "amount exceeds per-transaction limit"


def test_paying_entire_balance_is_allowed(client, pay):
    balance = client.get("/accounts/ACC-1002").json()["balance_paise"]
    res = pay(from_account="ACC-1002", to_account="ACC-1003", amount_paise=balance)
    assert res.status_code == 201
    assert client.get("/accounts/ACC-1002").json()["balance_paise"] == 0


def test_duplicate_idempotency_key_returns_409_and_does_not_debit_twice(client, pay):
    first = pay(amount_paise=1_000, key="same-key")
    assert first.status_code == 201
    balance_after_first = client.get("/accounts/ACC-1001").json()["balance_paise"]

    second = pay(amount_paise=1_000, key="same-key")
    assert second.status_code == 409
    assert client.get("/accounts/ACC-1001").json()["balance_paise"] == balance_after_first
