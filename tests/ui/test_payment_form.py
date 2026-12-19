"""End-to-end UI tests: drive the payment form in a real browser, then verify the backend."""
import re

import pytest
from playwright.sync_api import Page, expect

from tests.ui.pages.payment_page import PaymentPage

pytestmark = pytest.mark.ui


def test_successful_payment_shows_confirmation_and_updates_balance(page: Page, fresh_live_db):
    PaymentPage(page).open().pay(to_account="ACC-1002", amount_rupees="1500.50", method="RTGS")

    expect(page.get_by_role("status")).to_have_text(re.compile(r"Payment \d+ COMPLETED"))
    account = page.request.get("/accounts/ACC-1002").json()
    assert account["balance_paise"] == 1_000_000 + 150_050


def test_insufficient_funds_shows_error(page: Page, fresh_live_db):
    PaymentPage(page).open().pay(from_account="ACC-1003", to_account="ACC-1001", amount_rupees="10")

    status = page.get_by_role("status")
    expect(status).to_have_text("Error: insufficient funds")
    expect(status).to_have_class("error")


def test_paying_own_account_shows_error(page: Page, fresh_live_db):
    PaymentPage(page).open().pay(to_account="ACC-1001", amount_rupees="10")

    expect(page.get_by_role("status")).to_have_text("Error: cannot pay the same account")


def test_empty_amount_is_rejected(page: Page, fresh_live_db):
    PaymentPage(page).open().pay(to_account="ACC-1002", amount_rupees="")

    expect(page.get_by_role("status")).to_have_text("Error: invalid input")
