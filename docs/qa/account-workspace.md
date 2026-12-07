# Account workspace acceptance checks

## Registration
- [ ] Register with a unique username, valid email and password meeting Django validators.
- [ ] Confirm the server creates a sandbox wallet and returns its account number.
- [ ] Confirm duplicate username/email and invalid password responses are shown accessibly.
- [ ] Confirm the password field is cleared after a successful request.

## Login and session handling
- [ ] Login using a valid account and retrieve wallet and transfer history from the API.
- [ ] Confirm invalid credentials do not reveal whether a username exists.
- [ ] Confirm the DRF token is held in page memory only; it is not written to browser storage.
- [ ] Confirm reload or closing the page loses the in-memory session.
- [ ] Confirm logout clears token, wallet and history from React state.

## Wallet and transfer
- [ ] Confirm wallet balance is rendered from the API decimal string.
- [ ] Confirm API failures never fall back to a fabricated balance.
- [ ] Submit a transfer to a valid sandbox account and review beneficiary, amount and sandbox notice.
- [ ] Cancel the browser confirmation and confirm no request is sent.
- [ ] Confirm accepted transfer uses a fresh idempotency key and refreshes wallet and history.
- [ ] Confirm validation and insufficient-funds errors are announced in the status region.

## Accessibility
- [ ] Complete registration and login with keyboard only.
- [ ] Verify every input has a visible, associated label.
- [ ] Verify dynamic status is announced by assistive technology.
- [ ] Test at 200% zoom and a narrow mobile viewport.

## Security limitations

This workspace is a development sandbox, not a production session design. DRF tokens are held in JavaScript memory and are sent as Authorization headers. Before production, implement and independently review a same-origin backend-for-frontend with Secure, HttpOnly, SameSite cookies, CSRF protection, origin checks, session expiry and server-side token handling. Do not use real financial credentials or funds.
