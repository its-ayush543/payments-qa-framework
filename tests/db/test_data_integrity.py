"""Backend data validation: check what the API did by querying the database with SQL."""
import pytest

pytestmark = pytest.mark.db


def balance(db, account_id):
    return db.execute("SELECT balance_paise FROM accounts WHERE id = ?", (account_id,)).fetchone()[0]


def total_money(db):
    return db.execute("SELECT SUM(balance_paise) FROM accounts").fetchone()[0]


def test_payment_debits_source_and_credits_target(db, pay):
    before_from, before_to = balance(db, "ACC-1001"), balance(db, "ACC-1002")
    pay(amount_paise=75_000)
    assert balance(db, "ACC-1001") == before_from - 75_000
    assert balance(db, "ACC-1002") == before_to + 75_000


def test_payment_writes_one_ledger_row(db, pay):
    pay(amount_paise=12_345, method="BILL", key="ledger-check")
    rows = db.execute("SELECT * FROM payments WHERE idempotency_key = 'ledger-check'").fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert (row["amount_paise"], row["method"], row["status"]) == (12_345, "BILL", "COMPLETED")


def test_total_money_is_conserved_across_payments(db, pay):
    before = total_money(db)
    pay("ACC-1001", "ACC-1002", 100_000)
    pay("ACC-1002", "ACC-1003", 40_000)
    pay("ACC-1003", "ACC-1001", 10_000)
    assert total_money(db) == before


@pytest.mark.parametrize(
    "kwargs",
    [
        {"from_account": "ACC-1003", "amount_paise": 100},        # insufficient funds
        {"amount_paise": 20_000_001},                            # over limit
        {"to_account": "ACC-9999"},                              # unknown account
        {"from_account": "ACC-1001", "to_account": "ACC-1001"},  # same account
    ],
    ids=["insufficient-funds", "over-limit", "unknown-account", "same-account"],
)
def test_rejected_payment_leaves_no_trace(db, pay, kwargs):
    balances_before = db.execute("SELECT id, balance_paise FROM accounts ORDER BY id").fetchall()
    res = pay(**kwargs)
    assert res.status_code >= 400
    assert db.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 0
    balances_after = db.execute("SELECT id, balance_paise FROM accounts ORDER BY id").fetchall()
    assert [tuple(r) for r in balances_after] == [tuple(r) for r in balances_before]


def test_no_account_ever_goes_negative(db, pay):
    for _ in range(5):
        pay("ACC-1002", "ACC-1003", 300_000)  # 10,00,000 paise available: the 4th and 5th must fail
    negatives = db.execute("SELECT COUNT(*) FROM accounts WHERE balance_paise < 0").fetchone()[0]
    assert negatives == 0
    assert balance(db, "ACC-1002") == 100_000
