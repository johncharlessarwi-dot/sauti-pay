# Local development and API connection

## Frontend

1. Install Node.js 22 and project dependencies.
2. Copy .env.example to .env.local.
3. Set NEXT_PUBLIC_SAUTI_PAY_API_URL to the Django API origin, for example http://localhost:8000.
4. Start Next.js with npm run dev.
5. Open /account to use the API-backed sandbox account workspace. The root page remains a local voice-interaction prototype.

## Backend

1. Create a PostgreSQL database and a dedicated development role.
2. Set DJANGO_SECRET_KEY, DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST and POSTGRES_PORT.
3. Install backend/requirements.txt in a virtual environment.
4. Run migrations with python manage.py migrate --settings=config.settings.
5. Create a development user only with synthetic test details, or use the registration endpoint.
6. Start the API with python manage.py runserver 0.0.0.0:8000 --settings=config.settings.

## Cross-origin development

The API currently does not include a configured CORS middleware or production browser-session proxy. If the frontend and backend use different origins, browser requests may be blocked by the browser's same-origin policy. Do not work around this by allowing every origin in production. Prefer a same-origin BFF and an explicit allowlist for local development.

## Safety

All transfer endpoints currently operate on the internal sandbox ledger only. No real bank, card, GePG or mobile-money payment rail is integrated. Keep test data synthetic.
