# Phase 12 Learning Guide: Security Hardening, E2E Verification & Viva Summary

## Module-by-Module Completion & Evidence

| Module | Status | Evidence |
|---|---|---|
| Skeleton & Health | Complete | `test_health.py` (3/3 passed), `/api/v1/health`, `/status` |
| Design System & Public Pages | Complete | `npm run build` passed, browser checked at 375px/768px/1440px |
| Auth & Protected Routes | Complete | `test_auth.py` (9/9 passed), JWT + `token_blocklist` + rate limiting |
| Core DB, Profile, Preferences, AppShell | Complete | `test_phase4.py` (3/3 passed), MySQL migrations on `hercycle_dev` & `hercycle_test` |
| Period Tracker & Calendar | Complete | `test_cycle_service.py` (8/8 passed) & `test_periods.py` (2/2 passed) |
| Symptoms, Mood & Journal | Complete | `test_tracking.py` (3/3 passed), `MoodChart.jsx`, plain-text XSS safety |
| Education Modules | Complete | `test_education.py` (4/4 passed), 7 articles with verified HTTP 200 URLs |
| PDF Ingestion (Extract, Clean, Chunk) | Complete | `test_ingest.py` (5/5 passed), `flask create-admin`, `AdminKnowledge.jsx` |
| RAG Core & Retrieval Evaluation | In progress (live key pending) | `test_rag.py` (6/6 mocked passed); live `evaluate_retrieval.py` awaiting `GEMINI_API_KEY` |
| Personalized Luna AI Chat | Complete (mocked LLM) | `test_personalization.py` passed, consent gating & history filtering |
| Insights, Reminders & Data Controls | Complete | `test_phase11.py` (3/3 passed), JSON export & selective category delete |
| Security Hardening & E2E Flows | Complete | `test_security.py` (5/5 passed), `test_flows.py` (1/1 passed), `npm audit` (0 vulns) |

## Project Viva Summary

1. **Architecture:** React (Vite + Tailwind CSS v4) communicates over HTTPS/JSON + JWT with a layered Flask REST API (`routes` → `schemas` → `services` → `models`), backed by MySQL 8/9.5 for personal data, ChromaDB for shared medical PDFs only, and Google Gemini for embeddings & cited generation.
2. **Privacy & Safety:** Deterministic emergency rules (`safety.py`) run before any AI call; `ai_consent` and `journal_ai_consent` default to `false`; personal records are never embedded in ChromaDB; every query filters by `user_id` from the JWT.

## 5 Final Viva Questions & Answers

1. **Why must gunicorn run with `workers = 1` when using local persistent ChromaDB?**
   *Answer:* Local ChromaDB uses an embedded SQLite/HNSW index on disk; multiple gunicorn worker processes writing concurrently can cause file lock contention or stale reads.

2. **Why is `pip-audit` kept in `requirements-dev.txt` rather than `requirements.txt`?**
   *Answer:* `pip-audit` is a development/CI security-scanning tool and is not needed at runtime in the production container.

3. **How do security headers like `X-Frame-Options: DENY` and `Cache-Control: no-store` protect users?**
   *Answer:* `X-Frame-Options: DENY` prevents clickjacking inside iframes, `X-Content-Type-Options: nosniff` stops MIME-sniffing, and `Cache-Control: no-store` ensures browsers do not cache sensitive health API responses on shared devices.

4. **How did you verify that no user can access another user's records?**
   *Answer:* `test_security.py` runs two-user attack tests on every ID-based route (`/periods`, `/symptoms`, `/moods`, `/journal`, `/reminders`, `/chat/sessions`), confirming every cross-user request returns `404`.

5. **What is required before switching `GEMINI_PAID_TIER` from `false` to `true`?**
   *Answer:* Attaching a billing-enabled Google Cloud project to `GEMINI_API_KEY` so prompts are not used for model training or human review under Gemini's unpaid-tier terms.
