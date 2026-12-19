"""Demo payments service: the system under test.

A deliberately small FastAPI app modelled on retail-banking payment flows
(EFT / RTGS-style transfers and bill payments). It exists so the test suite
has something realistic to exercise: validation rules, idempotency,
balance updates and a simple web form.
"""
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.db import connect, init_db

STATIC_DIR = Path(__file__).parent / "static"
MAX_TRANSFER_PAISE = 20_000_000  # Rs 2,00,000 per transaction


class PaymentRequest(BaseModel):
    from_account: str = Field(pattern=r"^ACC-\d{4}$")
    to_account: str = Field(pattern=r"^ACC-\d{4}$")
    amount_paise: int = Field(gt=0)
    method: Literal["EFT", "RTGS", "BILL"]


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="Demo Payments Service")
    conn = connect(db_path or os.environ.get("PAYMENTS_DB", ":memory:"))
    init_db(conn)
    app.state.db = conn

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/accounts/{account_id}")
    def get_account(account_id: str):
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="account not found")
        return dict(row)

    @app.post("/payments", status_code=201)
    def create_payment(req: PaymentRequest, idempotency_key: str = Header(..., alias="Idempotency-Key")):
        existing = conn.execute(
            "SELECT * FROM payments WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        if existing is not None:
            raise HTTPException(status_code=409, detail="duplicate idempotency key")
        if req.from_account == req.to_account:
            raise HTTPException(status_code=422, detail="cannot pay the same account")
        if req.amount_paise > MAX_TRANSFER_PAISE:
            raise HTTPException(status_code=422, detail="amount exceeds per-transaction limit")

        source = conn.execute("SELECT * FROM accounts WHERE id = ?", (req.from_account,)).fetchone()
        target = conn.execute("SELECT * FROM accounts WHERE id = ?", (req.to_account,)).fetchone()
        if source is None or target is None:
            raise HTTPException(status_code=404, detail="account not found")
        if source["balance_paise"] < req.amount_paise:
            raise HTTPException(status_code=422, detail="insufficient funds")

        with conn:  # one transaction: debit, credit and ledger row together
            conn.execute(
                "UPDATE accounts SET balance_paise = balance_paise - ? WHERE id = ?",
                (req.amount_paise, req.from_account),
            )
            conn.execute(
                "UPDATE accounts SET balance_paise = balance_paise + ? WHERE id = ?",
                (req.amount_paise, req.to_account),
            )
            cur = conn.execute(
                "INSERT INTO payments (idempotency_key, from_account, to_account, amount_paise, method, status)"
                " VALUES (?, ?, ?, ?, ?, 'COMPLETED')",
                (idempotency_key, req.from_account, req.to_account, req.amount_paise, req.method),
            )
        return {"id": cur.lastrowid, "status": "COMPLETED", **req.model_dump()}

    @app.get("/payments/{payment_id}")
    def get_payment(payment_id: int):
        row = conn.execute("SELECT * FROM payments WHERE id = ?", (payment_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="payment not found")
        return dict(row)

    @app.get("/")
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
