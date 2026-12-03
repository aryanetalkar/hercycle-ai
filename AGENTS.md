# AGENTS.md — HerCycle AI Development Rules

This file governs all AI coding agents working on **HerCycle AI**. Follow every rule below without exception.

## Core Rules

1. **Blueprint First:** `docs/BLUEPRINT.md` is the single source of truth. Read the relevant sections of `docs/BLUEPRINT.md` and `docs/PROGRESS.md` before making any change.
2. **Preserve Working Code:** Inspect existing code first. Preserve working features. Never rewrite or delete working code without explaining why and asking the user first.
3. **One Complete Phase at a Time:** Implement only the current phase, completely. No placeholders, `TODO` stubs, hard-coded users, dummy data standing in for real features, or fake AI/RAG responses. Mocks are allowed **only** inside automated tests (`backend/tests/`).
4. **No Invented Facts or Credentials:** Never invent API keys, passwords, medical facts, references, or URLs. Use clear placeholders (e.g., in `.env.example`) and tell the user what to supply.
5. **Secrets Management:** Store secrets only in `backend/.env`. Never print, log, or commit secrets, tokens, or personal health data. Anything prefixed with `VITE_` in `frontend/` is public—never put secrets there.
6. **Strict User Isolation:** Every personal-data query must filter by the `user_id` extracted from the JWT (never from request bodies or AI output). Another user's record must return `404`. Admin routes must verify `role == 'admin'` in the database.
7. **Verify Before Deviating:** If something is unclear, conflicts with `docs/BLUEPRINT.md`, or a library/model has changed, check official documentation first, then inform the user before deviating.
8. **Ask Before Destructive Actions:** Always ask the user before deleting files, resetting a database, dropping tables, or running destructive commands.
9. **Student-Friendly Modularity & Learning Docs:** Write simple, readable, modular code (backend layers: `routes` → `schemas` → `services` → `models`). The developer is a 5th-semester Information Science student: after each phase, write `docs/learning/phase-N.md` explaining what was built, why, how data flows, and **5 viva questions with answers**.
10. **Verify by Running:** Verify your work by actually running it (`pytest`, `npm run build`, API requests, and browser checks at 375px, 768px, 1440px where applicable). Report what passed, what failed, and what you could not test. Never claim an untested thing works.
11. **Phase Completion Handoff:** Update `docs/PROGRESS.md` and `README.md` after each phase, then **stop and wait** for the user's review before starting the next phase.

## Non-Negotiable Product & Safety Limits

- **Educational only:** No diagnosis, prescriptions, or dosing advice.
- **No fertility/ovulation/contraception predictions.**
- **18+ only:** Users must confirm they are 18 or older at registration (`adult_confirmed_at`). Do not collect date of birth.
- **Safety & RAG:** Emergency rules in `safety.py` run before any AI call. Medical answers must be grounded in retrieved `ChromaDB` chunks with verified `[S1]`, `[S2]` citations built from stored metadata. Personal data is never embedded or stored in `ChromaDB`.
- **Gemini Data Terms:** Keep `GEMINI_PAID_TIER=false` by default and display the demo-mode fictional-data notice while false.
