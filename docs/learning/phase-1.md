# Phase 1 Learning Guide: Project Skeleton & Full-Stack Connectivity

## What Was Built

In Phase 1, we created the complete folder structure for **HerCycle AI** and connected the three core layers:
- **Frontend (`frontend/`):** A React app bundled with Vite, styled with Tailwind CSS v4 (`@tailwindcss/vite`), routed with `react-router-dom`, and communicating with the API through a centralized Axios client (`src/api/client.js`).
- **Backend (`backend/`):** A Flask application using the **app factory pattern** (`create_app`), environment-based configuration (`app/config.py`), SQLAlchemy + Flask-Migrate (`app/extensions.py`), CORS restricted to the frontend origin, standardized JSON error handling (`app/utils/errors.py`), and a `/api/v1/health` route (`app/routes/health.py`).
- **Tests (`backend/tests/test_health.py`):** Automated `pytest` tests verifying startup validation when environment variables are missing, `200 OK` when MySQL responds, and `503 Service Unavailable` with no leaked secrets or stack traces when MySQL is down.

## Why Each Part Exists

- **App Factory (`create_app`):** Instead of creating a global `app` object at import time, wrapping creation in a function lets us pass different configurations (`development`, `testing`, `production`) cleanly without side effects.
- **Fail-Fast Config (`require_env`):** Checking `SECRET_KEY` and `DATABASE_URL` at startup ensures the server never boots with insecure defaults or silent misconfigurations.
- **Standard Error Envelope:** Returning `{"error": {"code": "...", "message": "...", "fields": {}}}` for all errors gives the React frontend one predictable structure to read, while hiding internal stack traces and database passwords.
- **Centralized Axios Client:** Putting `baseURL` from `VITE_API_URL` in one file (`src/api/client.js`) means future phases can attach JWT headers and intercept `401` responses in one place instead of repeating URLs in every component.

## How Data Flows

1. The browser loads `App.jsx`, which mounts `HealthStatusPage` and sets state to `loading`.
2. `useEffect` calls `apiClient.get("/health")`, sending `GET http://localhost:5000/api/v1/health`.
3. Flask-CORS checks the `Origin` header (`http://localhost:5173`) against `CORS_ORIGINS`.
4. `health_bp` executes `SELECT 1` via SQLAlchemy against MySQL.
5. If MySQL responds, Flask returns `200 OK` with `{"status": "ok", "app": "ok", "database": "ok"}`, and React renders the success state.
6. If MySQL is down or unreachable, `SQLAlchemyError` is caught, a safe warning (without credentials) is logged, and Flask returns `503` with `DATABASE_UNAVAILABLE`, which React displays in the error state.

## 5 Viva Questions & Answers

1. **Why do we use the Flask application factory pattern (`create_app`) instead of `app = Flask(__name__)` at the top level?**
   *Answer:* It allows creating multiple independent app instances with different configurations (e.g., `development` vs. `testing`), prevents circular imports between `app` and extensions like `db`, and makes automated testing with `pytest` clean and isolated.

2. **Why does `backend/.env` stay out of Git while `backend/.env.example` is committed?**
   *Answer:* `backend/.env` holds real secrets (`SECRET_KEY`, database passwords, API keys) that must never be exposed in version control. `.env.example` documents which variable names are required using safe placeholders so any developer can set up their own `.env`.

3. **Why is `VITE_` prefixed on frontend environment variables like `VITE_API_URL`, and why must secrets never use it?**
   *Answer:* Vite only exposes environment variables prefixed with `VITE_` to browser JavaScript code. Because anything sent to the browser is public and inspectable by any user, `VITE_` variables must only hold public values like the API base URL, never secrets.

4. **What does `SELECT 1` in `/api/v1/health` verify, and why return HTTP 503 instead of 500 when it fails?**
   *Answer:* `SELECT 1` is a lightweight query that confirms the Flask app can open a connection and talk to MySQL without needing any tables yet. Returning `503 Service Unavailable` accurately signals that the server is running but a required dependency (the database) is temporarily down.

5. **How does `errors.py` protect security when an unexpected exception occurs?**
   *Answer:* It catches unhandled exceptions globally, logs only the exception class name (avoiding request payloads, tokens, or database URLs), and returns a generic JSON error message (`INTERNAL_ERROR`) without any Python stack trace.
