# HerCycle AI — Security Checklist

## Verified Controls

- [x] **Authentication:** 60-minute JWTs stored in `sessionStorage`; logout and account deletion add `jti` to `token_blocklist`.
- [x] **Password Security:** Werkzeug salted hashing (`generate_password_hash`), minimum 8 characters, never logged or returned in API responses.
- [x] **18+ Gate:** `is_adult=true` required at registration (`adult_confirmed_at` recorded); date of birth is never collected.
- [x] **Strict User Isolation:** Every personal-data query filters by `user_id` from the JWT; accessing another user's ID returns `404` (verified across all ID-based routes in `test_security.py`).
- [x] **Admin RBAC:** `@admin_required` verifies `role == 'admin'` in MySQL (`403` for normal users).
- [x] **Rate Limiting:** `Flask-Limiter` on `/auth/register`, `/auth/login`, and `/chat/sessions/<id>/messages`.
- [x] **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `Cache-Control: no-store`.
- [x] **Input & Upload Validation:** Marshmallow schemas on all JSON payloads; `%PDF-` signature check, 20 MB cap, SHA-256 duplicate check, and cleanup on failed uploads.
- [x] **Safe Rendering:** React JSX renders all user/AI/journal text as plain text (no `dangerouslySetInnerHTML`).
- [x] **Secrets & Git Hygiene:** `backend/.env` is git-ignored; zero `.env` files or API keys found in Git history.

## Dependency Audit Notes

- **`npm audit`:** `0` vulnerabilities found.
- **`pip-audit -r backend/requirements.txt`:** `pip-audit` (added as dev-only in `backend/requirements-dev.txt`) reported 5 advisories on `chromadb==1.5.9` (`PYSEC-2026-311`, `PYSEC-2026-3813`, `PYSEC-2026-3814`, `PYSEC-2026-3815`) with no upstream fix version released yet. Mitigation: ChromaDB runs strictly as an internal local store (never exposed publicly, `anonymized_telemetry=False`) and should be upgraded as soon as a patched `chromadb` release is available.
