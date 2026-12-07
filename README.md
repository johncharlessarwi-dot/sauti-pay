# SAUTI PAY

Voice-first web transaction system prototype for visually impaired users.

> **Sandbox only.** The current application uses sample data and local simulation. It does not connect to banks, cards, GePG, or mobile-money providers. No real funds are moved.

## Scope

This repository follows the supplied project dissertation's separation of concerns:

1. Voice interaction and accessible user interface
2. Transaction processing and business rules
3. Persistent data storage

The dissertation identifies Flutter/Dart, Python/Django REST Framework, and a relational database (PostgreSQL in the supplied project brief). The initial browser prototype is built with Next.js to validate the web interaction. The server-side API and persistent database are planned work and are not represented as complete.

## Current implementation

- Kiswahili and English interface
- Browser speech recognition and speech synthesis when supported
- Typed command fallback
- Sample balance and transaction history
- Explicitly reviewed, local-only simulated transfers
- Transaction helper unit tests

## Safety boundaries

- Voice recognition is an input method, not identity verification.
- Do not enter real credentials, PINs, card details, or banking information.
- A production system must use conventional authentication and authorization.
- A production ledger must enforce atomic writes, idempotency, audit trails, and server-side validation.
- Payment integrations require separate legal, security, provider, and operational review.

## Development

```bash
npm install
npm run dev
npm test
npm run typecheck
npm run lint
npm run build
```

## Dissertation alignment notes

The supplied dissertation contains a methodology discrepancy: the abstract refers to Waterfall while Chapter Three describes Agile. Its technology section identifies Python and Django, and the broader project brief identifies PostgreSQL. The implementation will document any deliberate web-stack adaptation rather than silently altering the source.

## Status

This is an actively developed prototype. Features not present in the code are not claimed as implemented. Deployment is intentionally deferred until implementation and verification are complete.
