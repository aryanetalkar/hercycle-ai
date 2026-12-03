# Phase 3 Learning Guide: Authentication & Protected Routes

## What Was Built

In Phase 3, we implemented full-stack authentication and route protection:
- **Database Models & Migration (`backend/app/models/`):** Created `User` (`users`), `UserPreference` (`user_preferences`, auto-created on registration), and `TokenBlocklist` (`token_blocklist`) matching Section 5 of the blueprint, plus the Alembic migration under `backend/migrations/versions/`.
- **Validation, Service & Routes (`backend/app/{schemas,services,routes}/auth.py`):**
  - `RegisterSchema` & `LoginSchema` (marshmallow) validate inputs, strip whitespace, enforce 8+ character passwords, matching confirmation, and `is_adult === true` (18+ confirmation).
  - `auth_service.py` normalizes emails to lowercase, hashes passwords with Werkzeug (`generate_password_hash`), never accepts `role` from the client, and issues 60-minute JWTs.
  - `auth.py` exposes `POST /api/v1/auth/register`, `POST /api/v1/auth/login` (both rate-limited to 10/minute via `Flask-Limiter`), `POST /api/v1/auth/logout`, and `GET /api/v1/auth/me`.
- **JWT Blocklist Callbacks (`backend/app/utils/jwt_callbacks.py`):** Checks `token_blocklist` on every protected request and returns standardized `401` JSON errors for missing, invalid, expired, or revoked tokens.
- **Frontend Auth (`frontend/src/`):** Built `AuthContext.jsx` (persisting the JWT in `sessionStorage` so sessions survive page refresh in the same tab), Axios request/response interceptors in `client.js`, `api/auth.js`, `Register.jsx`, `Login.jsx`, `Dashboard.jsx` (protected workspace), and `ProtectedRoute.jsx` (`ProtectedRoute` + `PublicOnlyRoute`).

## Why Each Part Exists

- **Token Blocklist (`token_blocklist`):** Because JWTs are stateless, simply deleting the token in the browser does not stop someone who copied it from reusing it. Storing the token's `jti` (JWT ID) in MySQL on logout lets the backend reject revoked tokens immediately.
- **Generic Login Error (`401`):** Returning `"Invalid email or password."` for both unknown emails and wrong passwords prevents attackers from discovering which email addresses are registered (user enumeration).
- **`sessionStorage` vs `localStorage`:** Keeping the JWT in `sessionStorage` limits exposure across tabs and clears the token when the tab closes, while still surviving same-tab refreshes.
- **`ProtectedRoute` & `PublicOnlyRoute`:** Guards prevent logged-out users from seeing private pages and redirect logged-in users away from `/login` and `/register`.

## How Data Flows

1. User submits `Register.jsx` -> `AuthContext.register()` -> `POST /api/v1/auth/register`.
2. `RegisterSchema` validates fields; `auth_service.register_user()` normalizes email, hashes password, creates `User` + `UserPreference` in MySQL, and returns `{ access_token, user }`.
3. `AuthContext` saves `access_token` in `sessionStorage` and sets `user`, redirecting to `/dashboard`.
4. On page refresh, `AuthContext` reads `sessionStorage`, Axios attaches `Authorization: Bearer <token>`, and `GET /api/v1/auth/me` re-hydrates `user`.
5. Clicking **Sign out** calls `POST /api/v1/auth/logout` (adding `jti` to `token_blocklist`) and clears `sessionStorage`.

## 5 Viva Questions & Answers

1. **Why do we store `password_hash` using Werkzeug instead of plain text or simple SHA-256?**
   *Answer:* Werkzeug's `generate_password_hash` uses salted, slow key derivation (scrypt/PBKDF2), which protects against rainbow tables and brute-force attacks even if the database is leaked.

2. **How does `POST /auth/logout` invalidate a JWT before its 60-minute expiration?**
   *Answer:* Every JWT has a unique `jti` claim. On logout, the backend saves that `jti` in `token_blocklist`, and `@jwt.token_in_blocklist_loader` checks that table on every `@jwt_required()` request.

3. **Why should `POST /auth/register` never accept a `role` field from the request body?**
   *Answer:* Allowing clients to send `role: "admin"` would be a privilege-escalation vulnerability. The backend always sets `role="user"` on registration, and admin accounts are created only via CLI.

4. **What happens in the React frontend when an API request returns HTTP `401`?**
   *Answer:* The Axios response interceptor in `client.js` removes the token from `sessionStorage` and dispatches `hercycle:unauthorized`, which `AuthContext` listens for to clear `user` state so `ProtectedRoute` redirects to `/login`.

5. **Why is `UserPreference` created automatically inside the same transaction as `User`?**
   *Answer:* It guarantees every user always has a 1–1 preferences row (with `ai_consent=false` and `journal_ai_consent=false` by default) so later features never encounter missing preference records.
