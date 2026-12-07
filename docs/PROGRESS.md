# HerCycle AI — Project Progress

Current Phase: **Phase 9 In Progress** (Mocked tests & RAG core ready; awaiting `GEMINI_API_KEY` for live evaluation)

| Phase | Title | Status | Notes |
|---|---|---|---|
| 1 | Project skeleton, Flask ↔ MySQL ↔ React connected | Complete | Health endpoint, Axios client, pytest & Vite build passing |
| 2 | Design system and landing page | Complete | Tailwind v4 tokens, 10 UI components, ErrorBoundary, Landing/Privacy/Status/404 pages |
| 3 | Authentication and protected routes | Complete | Users/preferences/blocklist migration, register/login/logout/me, rate limit, AuthContext, ProtectedRoute |
| 4 | Core database, profile, preferences, app shell | Complete | 7 core tables migrated, ownership helper, profile/preferences/dashboard APIs, AppShell, Profile & Settings |
| 5 | Period tracker, prediction, calendar | Complete | Pure cycle_service.py, periods CRUD, stats/prediction/calendar APIs, CycleChart, MonthCalendar, Periods & Calendar pages |
| 6 | Symptoms, mood, journal | Complete | Symptoms/moods/journal CRUD with filters & pagination, MoodChart, dashboard widgets, two-user & XSS tests |
| 7 | Education modules | Complete | 7 verified JSON articles, startup validation, public /education APIs, Learn & Article pages, review checklist |
| 8 | PDF ingestion: extract, clean, chunk | Complete | knowledge_documents migrated, create-admin CLI, extract/clean/chunk/ingest, AdminKnowledge UI |
| 9 | Embeddings, ChromaDB, retrieval, Gemini cited answers | In progress | RAG core, safety rules, citation checks & mocked tests built; real Gemini API evaluation pending `GEMINI_API_KEY` |
| 10 | Personalized Luna AI chat | Complete | personal_context.py, chat sessions/messages, consent & history filtering, Luna.jsx, isolation tests |
| 11 | Insights, reminders, data controls | Complete | Rule-based insights, UTC/timezone reminders & repeat rules, NotificationBell, JSON export, selective delete |
| 12 | Security and integration testing, deployment | Complete | Security headers, gunicorn/wsgi, test_security & test_flows (53/53 pytest), npm audit (0), SECURITY_CHECKLIST & DEPLOYMENT |
