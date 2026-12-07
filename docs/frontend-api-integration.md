# Frontend API integration

The typed API client in lib/api.ts connects the Next.js interface to the Django REST API.

## Endpoints

- POST /api/v1/auth/register/ — create a user and sandbox wallet.
- POST /api/v1/auth/token/ — obtain a DRF token.
- GET /api/v1/wallet/ — authenticated wallet summary.
- GET /api/v1/transfers/ — authenticated transfer history.
- POST /api/v1/transfers/ — sandbox transfer with an Idempotency-Key header.

Set NEXT_PUBLIC_SAUTI_PAY_API_URL to the Django API origin. This value is a public origin, not a secret.

## Security boundary

The client currently exposes a typed transport layer only. Do not persist DRF tokens in localStorage or sessionStorage. A production browser session must be mediated by a same-origin backend-for-frontend using Secure, HttpOnly, SameSite cookies, CSRF protection, origin checks, and server-side token storage. Until that boundary is implemented and reviewed, use only non-sensitive sandbox accounts.

## Payment safety

Speech recognition may fill a draft or navigate to read-only information. It must never authorize a transfer. Always display the beneficiary, account identifier, amount, currency, and sandbox status and require a separate explicit user confirmation before submitting.
