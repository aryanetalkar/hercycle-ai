# Phase 4 Learning Guide: Core Schema, Profile, Preferences & App Shell

## What Was Built

- **Core Database Models & Migration (`backend/app/models/`):** Added `Period`, `Symptom`, `Mood`, `HealthJournal`, `Reminder`, `ChatSession`, and `ChatMessage` with all Section 5 constraints, composite indexes, and `ON DELETE CASCADE` foreign keys, applied to `hercycle_dev`.
- **Owner-Scoped Helper (`backend/app/services/ownership.py`):** Shared `scoped_select` and `get_owned_or_none` helpers to enforce strict `user_id` isolation.
- **Profile, Preferences & Dashboard APIs (`backend/app/routes/`):**
  - `PUT /api/v1/users/me`, `PUT /api/v1/users/me/password`, `DELETE /api/v1/users/me` (password-confirmed cascade delete).
  - `GET/PUT /api/v1/preferences` (records `consent_updated_at` whenever `ai_consent` or `journal_ai_consent` changes).
  - `GET /api/v1/dashboard` (returns real counts or `null`).
- **Logged-in App Shell (`frontend/src/components/layout/AppShell.jsx` & pages):** Responsive desktop sidebar, collapsible tablet drawer, 5-item mobile bottom navigation, `Dashboard.jsx`, `Profile.jsx`, and `Settings.jsx`.

## Table Relationship Diagram

```mermaid
erDiagram
    users ||--|| user_preferences : "1-to-1"
    users ||--o{ periods : "1-to-many"
    users ||--o{ symptoms : "1-to-many"
    users ||--o{ moods : "1-to-many"
    users ||--o{ health_journal : "1-to-many"
    users ||--o{ reminders : "1-to-many"
    users ||--o{ chat_sessions : "1-to-many"
    chat_sessions ||--o{ chat_messages : "1-to-many"
```

## How Data Flows

1. After login, `AppShell` renders the responsive navigation and `<Outlet />`.
2. `Dashboard` calls `GET /api/v1/dashboard` with the JWT; Flask filters every table by `user_id` from the JWT and returns real counts or `null`.
3. `Settings` loads and updates `user_preferences`; toggling `ai_consent` or `journal_ai_consent` updates `consent_updated_at` on the server.
4. `Profile` lets the user update their name, change their password, or delete their account (which cascades in MySQL to remove all their rows and revokes their JWT).

## 5 Viva Questions & Answers

1. **Why do we use `ON DELETE CASCADE` on every `user_id` foreign key?**
   *Answer:* When a user deletes their account, the database automatically removes all their periods, symptoms, moods, journal entries, reminders, and chat history in one atomic operation without leaving orphan rows.

2. **Why does `GET /api/v1/dashboard` return `null` instead of `28` for unlogged cycle metrics?**
   *Answer:* The blueprint forbids assuming a 28-day cycle. Returning `null` lets the UI honestly display `"Not enough data"` until the user records at least two period start dates.

3. **Why does `DELETE /api/v1/users/me` require the user's password?**
   *Answer:* Account deletion is irreversible. Requiring the current password protects against someone using an unattended unlocked browser session to wipe the account.

4. **How does `ownership.py` prevent one user from accessing another user's records?**
   *Answer:* Every query filters by `model.user_id == user_id` where `user_id` comes strictly from the verified JWT, never from the request body.

5. **Why does `Settings.jsx` track `consent_updated_at` on the backend?**
   *Answer:* Recording the timestamp on the server provides a tamper-resistant audit trail of when the user opted in or out of AI personalization.
