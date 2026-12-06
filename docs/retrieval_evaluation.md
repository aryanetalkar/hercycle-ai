# Retrieval Evaluation & Threshold Calibration

## Status

- **Live Gemini API evaluation:** **Not yet run** (`GEMINI_API_KEY` is not configured in `backend/.env`).
- **Mocked unit & pipeline tests:** Passing in [test_rag.py](file:///c:/Users/ARYA/hercycle-ai/backend/tests/test_rag.py).

## How to Run Live Calibration

1. Set `GEMINI_API_KEY=<your-key>` in `backend/.env`.
2. Upload your trusted menstrual health PDFs via **Admin Knowledge** (`/admin/knowledge`) so their status is `ready`.
3. Run the evaluation script from `backend/`:

```powershell
.\venv\Scripts\python.exe scripts\evaluate_retrieval.py
```

4. Inspect the minimum cosine distances for the **15 in-scope** vs. **10 out-of-scope** questions, set `RAG_MAX_DISTANCE` in `backend/.env` between the highest in-scope distance and lowest out-of-scope distance, and record the observed numbers here.
