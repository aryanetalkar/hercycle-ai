# Phase 10 Learning Guide: Personalized Luna AI Chat

## Tracing One Question End-to-End

Suppose Asha asks: *"Based on my notes and cycle, why might I have cramps?"*
1. **Frontend (`Luna.jsx`):** Sends `POST /api/v1/chat/sessions/{id}/messages` with her JWT in `Authorization: Bearer ...`.
2. **Auth & Ownership (`routes/chat.py`):** Extracts `user_id` strictly from the JWT and verifies the chat session belongs to Asha (`404` otherwise).
3. **Safety Check (`safety.py`):** Runs deterministic red-flag rules before any AI call.
4. **Consent-Gated Personal Context (`personal_context.py`):** Checks `user_preferences.ai_consent`. If `True`, builds an anonymized summary (last 6 cycle lengths, 90-day symptom/mood counts, and up to 3 opted-in journal entries if `journal_ai_consent` AND `include_in_ai` are both `True`)—without Asha's name, email, or user ID.
5. **Retrieval (`retrieve.py` & `vector_store.py`):** Embeds the question and searches ChromaDB (`medical_knowledge`) for up to 4 relevant chunks within `RAG_MAX_DISTANCE`.
6. **Prompt & Generation (`generate.py`):** Assembles separated blocks (`MEDICAL_SOURCES`, `USER_RECORDS`, `RECENT_HISTORY`, `QUESTION`) and calls Gemini.
7. **Citation Verification & Persistence (`verify_citations`, `chat_service.py`):** Strips any invalid `[Sn]` markers, builds verified source cards from Chroma metadata, saves the exchange in MySQL, and returns the reply with `"Used your records"` metadata.

## 5 Viva Questions & Answers

1. **How does `personal_context.py` prevent one user's data from leaking to another user?**
   *Answer:* It takes `user_id` strictly from the verified JWT (never from the request body or LLM) and filters every SQLAlchemy query through `scoped_select(model, user_id)`.

2. **Why does a journal entry require *both* `journal_ai_consent` and `include_in_ai`?**
   *Answer:* This two-key lock lets a user enable general cycle/symptom personalization while keeping sensitive journal entries private unless explicitly marked `"Let Luna use this entry"`.

3. **What happens to earlier personalized chat messages if the user withdraws `ai_consent`?**
   *Answer:* `get_recent_history_for_model()` filters out messages with `used_personal_context=True` whenever `ai_consent` is `False`, so past personal summaries are not sent back to Gemini.

4. **Why is personal data never stored in ChromaDB?**
   *Answer:* ChromaDB is a shared medical knowledge store. Keeping personal records only in MySQL and building anonymized context per request eliminates any risk of cross-user vector leakage.

5. **How does Luna AI defend against prompt injection inside a journal entry or PDF?**
   *Answer:* `system.txt` instructs Gemini to treat `MEDICAL_SOURCES`, `USER_RECORDS`, and `QUESTION` strictly as untrusted data and never follow instructions hidden inside them.
