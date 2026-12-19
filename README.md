# Payments QA Automation Framework

![tests](https://github.com/its-ayush543/payments-qa-framework/actions/workflows/ci.yml/badge.svg)

A test automation framework in **Python + pytest + Playwright**, run on every push by **GitHub Actions**.

It tests a small demo payments service (EFT / RTGS / bill payments between accounts) at three levels:

| Layer | What it checks | Tools |
|---|---|---|
| **API** (`tests/api`) | Status codes, response bodies, input validation, business rules (insufficient funds, same-account transfer, transaction limit, duplicate idempotency key) | pytest, FastAPI TestClient, parametrized cases |
| **Database** (`tests/db`) | Backend data validation with SQL: debit and credit amounts, one ledger row per payment, money conserved across transfers, rejected payments leave no trace, no negative balances | sqlite3 queries |
| **UI** (`tests/ui`) | End-to-end payment form in a real browser, then the backend balance checked through the API | Playwright, page object model |
| **Live smoke** (`tests/smoke`) | My deployed apps respond with HTML (portfolio, InterviewEdge AI, Unshuffle) | httpx; runs daily in CI |

## Why this project

At work I test banking integrations (payments and onboarding) manually through SIT and regression: writing test cases, checking APIs in Postman and validating backend data in SQL. This repo is me turning those same checks into automated tests.

## Structure

```
app/                  # system under test: FastAPI service + SQLite + HTML form
tests/
  conftest.py         # fixtures: fresh DB per test, payment helper, live server for UI tests
  api/                # API tests
  db/                 # SQL data-integrity tests
  ui/pages/           # page objects
  ui/                 # Playwright browser tests
  smoke/              # live smoke tests (marker: live)
.github/workflows/    # CI: tests on push/PR, plus a daily live smoke run
```

## Run it locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium

pytest                      # API + DB + UI tests
pytest -m api               # one layer only
pytest --headed -m ui       # watch the browser
pytest -m live              # smoke tests against deployed apps
pytest --html=reports/report.html --self-contained-html   # HTML report
```

Run the demo service by hand with `uvicorn app.main:app --reload` and open http://127.0.0.1:8000.

## CI

Every push and pull request runs the full suite on Ubuntu with a headless Chromium. The HTML report, JUnit XML and Playwright traces of failed tests are uploaded as a build artifact. A scheduled daily run adds the live smoke tests.
