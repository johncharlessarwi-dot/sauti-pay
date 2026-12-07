# SAUTI PAY

Accessible voice-first transaction system prototype for visually impaired users.

> **Sandbox only:** this repository is a learning and evaluation prototype. Transfers are simulated locally; it does not connect to banks, cards, or mobile-money providers and must never be used to move real money.

## Project status

The initial web prototype is being established. The planned architecture follows the supplied dissertation's layered approach:

- Voice interaction and accessible user interface
- Transaction processing and validation
- Persistent data storage

The dissertation identifies Flutter/Dart, Python/Django REST Framework, and PostgreSQL. The first web demonstration uses Next.js and browser speech APIs to provide an accessible proof of concept. The production backend and database are separate implementation milestones.

## Current prototype

- English / Kiswahili interface
- Browser speech recognition and speech synthesis where supported
- Balance inquiry using clearly labelled sample data
- Transaction history using sample data
- Simulated transfer flow with explicit review and confirmation
- Typed controls as a fallback when speech APIs are unavailable

## Safety and security

- Voice input is not treated as proof of identity.
- No real financial credentials or payment rails are used.
- Never enter real PINs, passwords, card details, or bank credentials.
- A production system requires conventional authentication, authorization, server-side validation, atomic ledger operations, idempotency, audit logging, privacy controls, and independent security review.

## Development

Install dependencies with `npm install`, then run `npm run dev` and open http://localhost:3000.

## Source alignment notes

The dissertation contains a methodology discrepancy: the abstract describes Waterfall while Chapter Three describes Agile. Its technology discussion primarily identifies Flutter/Dart, Django REST Framework, and PostgreSQL, while prototype passages also mention JavaScript and browser speech APIs. These differences should be preserved and resolved explicitly during implementation rather than silently rewritten.

## License

To be selected by the repository owner.
