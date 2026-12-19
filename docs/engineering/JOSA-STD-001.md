# JOSA Enterprise Engineering Standard (JOSA-STD-001)

Version: 1.0 | Owner: JOHN ONLINE SERVICES AND APPLICATIONS | Effective: 2026-12-16

## Purpose
This repository follows JOSA's enterprise engineering baseline. The standard is a target and release policy, not a claim that every capability is already implemented.

## Architecture
- Prefer Next.js, React and strict TypeScript for web applications.
- Prefer PostgreSQL and Prisma for new relational-data projects.
- Preserve existing providers and schemas until a reviewed migration plan, backup, rollback plan, and compatibility tests are approved.
- Separate presentation, business logic, and data access. Validate untrusted input server-side with typed schemas.
- Document architecture decisions, data flows, environment variables, and operational dependencies.

## Product quality
- Responsive, mobile-first interfaces with consistent design tokens.
- Accessible semantic UI, keyboard navigation, visible focus, and reduced-motion support.
- Meaningful loading, empty, validation, success, and error states.
- Animations must not impair accessibility, battery, or performance.
- AI features must be server-mediated, validated, rate-limited, cost-monitored, and have outage/fallback handling.
- Admin features require server-side RBAC and audit events for sensitive actions.
- PWA caching must never expose private/authenticated responses through shared caches.
- English and Kiswahili localization where required by product scope.
- Analytics must minimize personal data and honor privacy/consent requirements.

## Security
- Apply OWASP secure-development practices and least privilege.
- Enforce authorization on every protected server operation.
- Protect sessions/cookies; apply CSRF/XSS/injection defenses and rate limits.
- Keep secrets out of source control; provide only safe placeholders in .env.example.
- Scan dependencies and remediate critical/high vulnerabilities before release or document an approved exception.
- Maintain backups and verify restoration for persistent production data.
- Never log passwords, tokens, payment credentials, or unnecessary personal data.

## Testing and delivery
- Run lint, typecheck, unit/integration tests, end-to-end tests, and production build where supported.
- Validate database migrations on staging before release.
- Verify SEO, accessibility, performance, PWA behavior, localization, analytics, and important user journeys where applicable.
- Use pull requests, reviewable commits, CI evidence, monitoring, rollback notes, and release documentation.
- Do not deploy production from an unreviewed feature branch.

## Acceptance rule
A checkbox is not evidence. Each requirement must be marked PASS with evidence, FAIL with a remediation issue, NOT APPLICABLE with a reason, or NOT VERIFIED when evidence is missing. A project is not production-ready while critical blockers remain.

## Existing-project safety
This standard does not authorize unplanned database, authentication, payment, storage, or hosting-provider replacement. Existing systems require baseline audit and a risk-controlled migration plan before architectural changes.

Engineering principle: Build products that work, protect users, perform reliably, remain maintainable, and deliver measurable value.
