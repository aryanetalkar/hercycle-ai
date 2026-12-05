# Phase 6 Learning Guide: Symptoms, Mood & Health Journal

## What Was Built

- **Backend CRUD & Validation (`backend/app/schemas/tracking.py`, `services/tracking_service.py`, `routes/{symptoms,moods,journal}.py`):**
  - Full CRUD for `/api/v1/symptoms`, `/api/v1/moods`, and `/api/v1/journal` with `from`/`to` date filters and pagination (`per_page` capped at 100).
  - Enforced owner-scoped `404` isolation, future-date rejection in the user's timezone, intensity `1–5`, allowed mood enums, duplicate `409` handling, and `include_in_ai=false` by default on journal entries.
  - Updated `GET /api/v1/dashboard` with `recent_symptoms` and `mood_overview` (last 30 days).
- **Frontend Trackers & Charts (`frontend/src/`):**
  - Built `Symptoms.jsx` (quick chips, 1–5 intensity buttons, custom symptom input, filters, pagination, edit/delete modals), `Mood.jsx`, `Journal.jsx` (`"Let Luna use this entry"` off by default, unsaved-text `beforeunload` warning, plain-text rendering of content), `MoodChart.jsx`, and updated `Dashboard.jsx` & `AppShell.jsx`.

## How Data Flows

1. Selecting a quick chip and submitting on `Symptoms.jsx`, `Mood.jsx`, or `Journal.jsx` sends a JWT-authenticated `POST` request.
2. Marshmallow validates types/ranges; `tracking_service.py` checks `log_date <= today` in the user's timezone.
3. SQLAlchemy saves the row scoped to `user_id` from the JWT (catching duplicate unique-constraint violations as HTTP `409`).
4. `Dashboard.jsx` fetches `GET /api/v1/dashboard` and renders `MoodChart` and `Recent Symptoms` from real database records.

## 5 Viva Questions & Answers

1. **Why does React render journal text safely even if a user types `<script>alert(1)</script>`?**
   *Answer:* React automatically escapes text nodes in JSX (`{item.content}`), so script tags are displayed as harmless plain text rather than executed as HTML. We never use `dangerouslySetInnerHTML`.

2. **Why is `include_in_ai` off (`false`) by default on every journal entry?**
   *Answer:* Health journal notes are deeply personal; requiring explicit per-entry opt-in (in addition to `journal_ai_consent` in Settings) follows privacy-by-default.

3. **How do we prevent duplicate symptom or mood logs on the same day?**
   *Answer:* Both MySQL (`UNIQUE(user_id, log_date, symptom_type, custom_name)` and `UNIQUE(user_id, log_date, mood)`) and the API catch `IntegrityError` and return HTTP `409 Conflict`.

4. **Why do we cap `per_page` at 100 on list endpoints?**
   *Answer:* Capping page size prevents a single request from loading thousands of rows into memory at once, protecting API latency and database performance.

5. **Why must journal content never appear in backend server logs?**
   *Answer:* Server logs are often stored in plain text or shared monitoring tools; logging personal health notes would leak sensitive user data.
