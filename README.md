# HerCycle AI

An educational women's menstrual health & wellness platform using RAG and personalized insights.

> **Educational Tool Only:** HerCycle AI does not provide medical diagnosis, prescriptions, or dosing advice, and does not predict fertility, ovulation, or contraception. Users must confirm they are 18+ at registration.

## Current Status

- **Phase 1 (Complete):** Project skeleton with React (Vite + Tailwind CSS) connected to Flask REST API and MySQL.
- **Phase 2 (Complete):** Design system (`frontend/src/components/ui/`), public layout & error boundary, Landing page (`/`), Privacy summary (`/privacy`), System Status (`/status`), and 404 page.
- **Phase 3 (Complete):** Authentication (`users`, `user_preferences`, `token_blocklist`), JWT with blocklist & rate limiting, `AuthContext`, `Register`/`Login` pages, and `ProtectedRoute`.
- **Phase 4 (Complete):** Core database schema (`periods`, `symptoms`, `moods`, `health_journal`, `reminders`, `chat_sessions`, `chat_messages`), `ownership.py`, Profile/Preferences/Dashboard APIs, and responsive `AppShell`.
- **Phase 5 (Complete):** Period tracker CRUD, pure `cycle_service.py` (Section 7 rules), monthly calendar API & UI, and Chart.js cycle history chart.
- **Phase 6 (Complete):** Daily symptoms, mood, and health journal trackers with date filters, pagination, `MoodChart`, and dashboard widgets.
- **Phase 7 (Complete):** Referenced education modules (7 topics) with startup validation, category/search APIs, `Learn` and `Article` pages.
- **Phase 9 (In Progress):** Grounded RAG core (`embeddings.py`, `vector_store.py`, `safety.py`, `retrieve.py`, `generate.py`, `rag_service.py`) and mocked tests built; awaiting `GEMINI_API_KEY` for live calibration.
- **Phase 10 (Complete):** Personalized Luna AI chat (`personal_context.py`, chat sessions/messages, consent-gated history, `Luna.jsx`, and two-user isolation tests).
- **Phase 11 (Complete):** Rule-based insights, UTC/timezone reminders, `NotificationBell`, JSON data export, and selective category deletion.
- **Phase 12 (Complete):** Security hardening, E2E & two-user attack tests, `pip-audit` / `npm audit`, production WSGI/Gunicorn config, and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). See [docs/PROGRESS.md](docs/PROGRESS.md) for the full roadmap.

## Prerequisites (Windows)

- Python 3.11+
- Node.js 20+ & npm
- MySQL 8+ (or MySQL 9.5+)
- Git

## 1. Database Setup (MySQL)

Connect to MySQL as an administrator (e.g., `mysql -u root -p`) and run the following SQL to create the development and test databases with a dedicated non-root user (replace `<YOUR_DB_PASSWORD>` with a strong password):

```sql
CREATE DATABASE IF NOT EXISTS hercycle_dev
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS hercycle_test
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'hercycle_user'@'localhost'
  IDENTIFIED BY '<YOUR_DB_PASSWORD>';

GRANT ALL PRIVILEGES ON hercycle_dev.* TO 'hercycle_user'@'localhost';
GRANT ALL PRIVILEGES ON hercycle_test.* TO 'hercycle_user'@'localhost';
FLUSH PRIVILEGES;
```

## 2. Backend Setup (Windows PowerShell)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and replace `<YOUR_SECRET_KEY>` and `<YOUR_DB_PASSWORD>` with your values. Then start the Flask server:

```powershell
python run.py
```

The API will run at `http://127.0.0.1:5000`. Health endpoint: `GET http://127.0.0.1:5000/api/v1/health`.

## 3. Frontend Setup (Windows PowerShell)

Open a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open the URL printed by Vite (default `http://localhost:5173`) to view the System Health Status page.

## 4. Verification Commands

Run backend tests:

```powershell
cd backend
.\venv\Scripts\pytest.exe
```

Build the frontend for production:

```powershell
cd frontend
npm run build
```
