# API Reference

All endpoints are rooted at `/api/v1/`. Responses are JSON. The API is a sandbox ledger only; it does not contact a bank, card network, or mobile-money provider.

## Health

`GET /api/v1/health/`

Public readiness response. The endpoint opens a database connection before reporting healthy status. A healthy response returns HTTP 200 with `checks.database: available`; a database outage returns HTTP 503 with a generic degraded response and no connection details. The service mode remains `sandbox`.

## Register

`POST /api/v1/auth/register/`

Public endpoint, limited to five registration attempts per client per hour.

Request:

```json
{
  "username": "asha",
  "email": "asha@example.test",
  "password": "Use-a-strong-unique-password"
}
```

Creates a user, a zero-balance TZS wallet, and an API token in one database transaction. Password validation uses Django's configured validators. Never reuse a real banking password.

## Obtain a token

`POST /api/v1/auth/token/`

Submit the registered username and password using the DRF token-authentication endpoint. Keep tokens private. Voice recognition is not authentication and must never be used as a substitute for a password or other approved factor.

## Wallet

`GET /api/v1/wallet/`

Requires `Authorization: Token <token>`. Returns only the authenticated user's wallet number, balance, currency, status, and `mode: sandbox`.

## Transfers and history

`GET /api/v1/transfers/`

Requires token authentication. Returns up to the latest 100 transfers involving the authenticated wallet.

`POST /api/v1/transfers/`

Requires token authentication and an `Idempotency-Key` request header (maximum 80 characters).

Request:

```json
{
  "recipient_account": "SP123456789ABC",
  "amount": "1250.50",
  "narration": "School fees"
}
```

The server validates the recipient, account states, currency, positive two-decimal amount, available balance, and self-transfer restrictions. It locks both accounts in stable primary-key order, applies the balance changes inside a database transaction, and writes matching debit and credit ledger entries. Repeating the same request with the same idempotency key returns the original transfer without debiting twice. Reusing the key for a different request is rejected.

A newly created transfer returns HTTP 201; an idempotent replay returns HTTP 200. Validation failures return HTTP 400. A missing wallet returns HTTP 404. Every response identifies the mode as `sandbox`.

## Security and production boundary

- All wallet and transfer endpoints require token authentication.
- Anonymous registration has a scoped throttle; general anonymous and authenticated API traffic also has default throttles.
- Amounts are validated in the API and again in the ledger service. Database constraints protect positive amounts, non-negative balances, TZS currency, and distinct transfer accounts.
- Ledger entries reject instance saves, instance deletes, queryset updates, and queryset deletes after creation.
- Current tests use SQLite for fast CI. SQLite does not provide PostgreSQL's `SELECT ... FOR UPDATE` row-locking semantics; concurrency guarantees must be verified with PostgreSQL integration tests before production use.
- This API is not a production payment service. Do not connect real funds until authentication, monitoring, operational controls, independent security review, and regulated payment-provider integration are completed.
