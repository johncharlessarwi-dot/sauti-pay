# Architecture and implementation boundaries

## Source-driven logical layers

The supplied dissertation describes a separation between voice interaction, transaction processing, and data storage. SAUTI PAY keeps those responsibilities isolated.

| Layer | Responsibility | Current state |
|---|---|---|
| Voice interaction | Speech recognition, command interpretation, spoken response, accessible UI | Browser prototype |
| Transaction processing | Validate beneficiary and amount, review and confirm, record transaction | Local demo helpers only |
| Data storage | Users, accounts, transactions, authentication logs, voice commands, audio feedback, system logs | Not implemented |

## Planned server-side model

The dissertation's ERD discussion names seven core entities:

- USER
- ACCOUNT
- TRANSACTION
- AUTHENTICATION_LOG
- VOICE_COMMAND
- AUDIO_FEEDBACK
- SYSTEM_LOG

The persistent schema must be normalized and must never trust a client-side balance or transaction result.

## Security invariants

1. Voice transcription is never accepted as authentication.
2. A transaction must be bound to an authenticated session and an authorized account.
3. Beneficiary and amount must be read back and explicitly confirmed.
4. Server-side validation is authoritative.
5. Ledger debit and credit entries must commit atomically.
6. An idempotency key must prevent duplicate processing after retries.
7. Security-sensitive events must be auditable without logging secrets.
8. The demo must remain disconnected from real payment rails.

## Planned API boundary

The browser client will call a versioned API. The API owns authentication, authorization, transaction validation, ledger writes, and audit logging. Voice APIs remain an optional presentation layer; typed interaction must remain available.

## Technology notes

The dissertation discusses Python and Django for backend processing and relational storage. PostgreSQL is the selected target database in the supplied project requirements. The current Next.js client is a web-prototype adaptation, not a claim that the dissertation originally specified Next.js.
