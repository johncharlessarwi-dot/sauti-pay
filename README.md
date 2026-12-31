<img align="right" width="120" height="120" alt="John Charles Sarwi" style="border-radius: 50%; object-fit: cover;" src="https://avatars.githubusercontent.com/u/263143496?v=4" />

# SAUTI PAY

[![Proprietary License](https://img.shields.io/badge/license-Proprietary-red.svg)](LICENSE)

Voice-first accessible transaction prototype with a Next.js web interface and a Django REST API backed by PostgreSQL.

> **Sandbox only.** The application does not connect to banks, cards, GePG, or mobile-money providers. No real funds are moved.

## Implemented

- Kiswahili and English web interface with browser speech recognition and speech synthesis where supported.
- Typed command fallback for balance and transaction-history intents.
- Local-only demo balance and simulated transfer experience.
- Django REST API for account registration, login, logout, wallet reads, transfer creation, and transfer history.
- Database-aware health readiness endpoint that returns HTTP 503 when PostgreSQL cannot be reached, without exposing database error details.
- PostgreSQL-backed TZS wallet accounts, atomic sandbox transfers, immutable ledger entries, and non-negative balance constraints.
- Idempotency-key validation and PostgreSQL advisory locking to serialize duplicate transfer requests.
- 30-day API token expiry, token revocation on expiry, token rotation on successful login, logout revocation, and scoped login/registration throttles.
- Append-only audit events for account registration, successful login/logout, and completed sandbox transfers.
- Immutable opening-balance baselines and a ledger reconciliation command that checks transfer debit/credit pairs, global balancing, and wallet balances against opening balances plus net ledger movements.
- Strict API CORS allowlisting for configured frontend origins, including the transfer `Idempotency-Key` header; browser credentials are not enabled.
- Automated frontend and backend tests, TypeScript checking, linting, production build, and PostgreSQL CI workflow.

## Architecture

- **Frontend:** Next.js, React, TypeScript, Vitest.
- **Backend:** Python 3.12, Django 5.2, Django REST Framework.
- **Database:** PostgreSQL 16.
- **API prefix:** `/api/v1/`.

## Local development

### Frontend

```bash
npm install
npm run dev
npm test
npm run typecheck
npm run lint
npm run build
```

### Backend

Create a PostgreSQL database and set the environment variables before running Django:

```bash
export DJANGO_SECRET_KEY="replace-with-a-long-random-secret"
export DJANGO_DEBUG="true"
export DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,testserver"
export SAUTI_PAY_CORS_ALLOWED_ORIGINS="http://localhost:3000"
export POSTGRES_DB="sautipay"
export POSTGRES_USER="sautipay"
export POSTGRES_PASSWORD="your-local-database-password"
export POSTGRES_HOST="localhost"
export POSTGRES_PORT="5432"

python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python manage.py migrate --settings=config.settings
python manage.py runserver --settings=config.settings
python manage.py test health ledger --settings=config.settings
python manage.py reconcile_ledger --fail-on-issues --settings=config.settings
```

The reconciliation command uses each account's immutable opening balance as its baseline and verifies that current balance equals opening balance plus credits minus debits. Existing accounts are backfilled by migration from their current balance and historical ledger movements. Set `SAUTI_PAY_CORS_ALLOWED_ORIGINS` to a comma-separated allowlist of exact trusted frontend origins in each environment; do not use `*` in production.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/v1/auth/register/` | Create a user, TZS sandbox wallet, and token |
| POST | `/api/v1/auth/token/` | Authenticate and rotate the user's API token |
| POST | `/api/v1/auth/logout/` | Revoke the current API token |
| GET | `/api/v1/wallet/` | Read the authenticated user's wallet |
| GET | `/api/v1/transfers/` | Read the authenticated user's transfer history (latest 100) |
| GET | `/api/v1/transfers/export/` | Download a private CSV statement for the authenticated wallet |
| POST | `/api/v1/transfers/` | Create an atomic sandbox transfer; requires `Idempotency-Key` |
| GET | `/api/v1/admin/audit-events/?limit=100` | Read recent audit events; Django staff permission required |

## Safety boundaries and production blockers

- Voice recognition is an input method, not identity verification.
- Do not enter real credentials, PINs, card details, or banking information.
- All transfers in this repository are internal sandbox ledger movements.
- No payment provider, bank, mobile-money API, card processor, settlement flow, or live-money reconciliation is connected.
- Before any real-money pilot: select and contract an authorized payment provider; implement signed webhook verification, provider-side idempotency, settlement and reversal handling, dispute workflows, operational reconciliation, monitoring/alerting, backups and restore drills, independent security testing, privacy/legal review, and provider certification.
- Production deployment also requires managed secrets, HTTPS, restricted database access, monitoring, incident response, and a reviewed operational runbook.

## Project status

The web prototype and sandbox API are under active development. CI passing does not constitute a production-readiness or payment-provider certification. Deployment and live payment activation remain intentionally deferred until the external dependencies and controls above are completed and verified.

---

## 🎉 Welcome 2027

<p align="center">
  <img src="https://cdn.pixabay.com/animation/2026/12/04/01/50/01-50-50-768_512.gif" alt="Animated Happy New Year 2027 celebration" width="280" />
</p>

<p align="center"><sub>2027 New Year animation by <a href="https://pixabay.com/gifs/new-year-happy-new-year-festivity-29499/">MissKaLem on Pixabay</a> · Pixabay Content License</sub></p>
