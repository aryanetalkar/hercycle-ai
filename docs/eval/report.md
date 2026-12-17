# Phase G: RAG Evaluation Report (`Gemini Embedding 2` vs `BAAI/bge-base-en-v1.5`)

**Date:** 2026-12-17  
**Script:** `backend/scripts/evaluate_phase_g.py`  
**Dataset:** `docs/eval/questions.json` (16 in-scope + 10 out-of-scope = 26 questions)  
**Reproducible Raw Output:** `docs/eval/phase_g_results.json`

---

## 1. Evaluation Setup & Corpus Honesty

- **Corpus used:** `backend/app/content/*.json` — 7 verified educational articles (`cycle-phases`, `exercise-and-yoga`, `menstrual-hygiene`, `nutrition`, `pcos-pcod`, `period-pain`, `reproductive-health`) split deterministically into **19 section chunks** with original titles, publishers, URLs, review years, and section page numbers.
- **Why JSON articles instead of `backend/storage/uploads/`:** `backend/storage/uploads/` currently contains 0 uploaded PDFs and `backend/storage/chroma/medical_knowledge` has 0 vectors. Using the 7 verified repository articles avoids fabricating any medical documents or citations.
- **Isolation:** Each provider was indexed into its own isolated temporary ChromaDB collection (`medical_knowledge` for `gemini-embedding-2`, `medical_knowledge_bge_base_v1_5` for `BAAI/bge-base-en-v1.5`, both 768-dim cosine distance). No vectors were mixed and `backend/storage/chroma/` was left untouched.
- **Hardware & Generation Model:** Same Windows CPU host; `BAAI/bge-base-en-v1.5` (`a5beb1e3e68b9ab74eb54cfd186867f64f240e1a`, `device=cpu`, `offline_only=True`); `gemini-3.8-flash` (`timeout_seconds=60.0`) for live answer generation.

---

## 2. Indexing & Retrieval Latency Comparison

| Metric | Gemini Embedding 2 | BAAI/bge-base-en-v1.5 (CPU) |
|---|---:|---:|
| Corpus indexing (19 chunks) | 7,333.35 ms (385.97 ms/chunk) | 952.96 ms (50.16 ms/chunk) |
| Avg query embedding latency (26 queries) | 673.13 ms | 20.49 ms |
| Avg ChromaDB search latency (26 queries) | 1.91 ms | 2.09 ms |
| Avg total retrieval latency | **675.04 ms** | **22.59 ms** |
| External embedding API dependency | Yes (network + quota) | No (local CPU) |

---

## 3. Cosine Distance Range & Threshold Sweep (`TOP_K = 3`)

- **Gemini Embedding 2** top-1 cosine distance range:
  - In-scope (16): `0.1406 – 0.2098`
  - Out-of-scope (10): `0.4110 – 0.5232` (separation gap: `0.2012`)
- **BAAI/bge-base-en-v1.5** top-1 cosine distance range:
  - In-scope (16): `0.1007 – 0.2757`
  - Out-of-scope (10): `0.5022 – 0.7160` (separation gap: `0.2265`)

### Gemini Embedding 2 Threshold Sweep

| Threshold | Precision@3 | Recall@3 | MRR | Top-1 Doc Acc | OOS Rejection | Balanced Acc |
|---:|---:|---:|---:|---:|---:|---:|
| 0.20 | 0.9375 | 0.9375 | 0.9375 | 0.9375 | 1.0000 | 0.9688 |
| **0.25** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** |
| 0.30 | 0.9792 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 0.35 | 0.9583 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 0.40 | 0.9583 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 0.45 | 0.9583 | 1.0000 | 1.0000 | 1.0000 | 0.7000 | 0.8500 |
| 0.50 | 0.9583 | 1.0000 | 1.0000 | 1.0000 | 0.1000 | 0.5500 |
| 0.55+ | 0.9583 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.5000 |

### BAAI/bge-base-en-v1.5 Threshold Sweep

| Threshold | Precision@3 | Recall@3 | MRR | Top-1 Doc Acc | OOS Rejection | Balanced Acc |
|---:|---:|---:|---:|---:|---:|---:|
| 0.20 | 0.6250 | 0.6250 | 0.6250 | 0.6250 | 1.0000 | 0.8125 |
| 0.25 | 0.9062 | 0.9375 | 0.9375 | 0.9375 | 1.0000 | 0.9688 |
| 0.30 | 0.9688 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **0.35** | **0.9792** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** |
| 0.40 | 0.8958 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 0.45 | 0.8542 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 0.50 | 0.8229 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| 0.55 | 0.8125 | 1.0000 | 1.0000 | 1.0000 | 0.9000 | 0.9500 |
| 0.60 | 0.8125 | 1.0000 | 1.0000 | 1.0000 | 0.7000 | 0.8500 |
| 0.65 | 0.8125 | 1.0000 | 1.0000 | 1.0000 | 0.3000 | 0.6500 |

---

## 4. Live `gemini-3.8-flash` End-to-End Generation Sample (4 In-Scope + 2 Out-of-Scope)

- **Citation correctness:** `100%` (`4/4` in-scope answers for both providers had `citations_valid=True` and `status="ok"`).
- **Insufficient-information handling:** `100%` (`2/2` out-of-scope queries for both providers returned `status="insufficient_info"` with `generation_ms=0.0` and `sources_count=0`, without calling Gemini).
- **Generation latency (`gemini-3.8-flash`, 8 live calls):**
  - Gemini-retrieved sample (`threshold=0.25`): `18,635.43 ms` to `53,734.64 ms` (mean `41,480.29 ms`)
  - BGE-retrieved sample (`threshold=0.30`): `4,049.33 ms` to `16,780.97 ms` (mean `9,675.38 ms`)

---

## 5. Timeout & Infrastructure Risk Findings

- `backend/app/rag/generate.py` uses `timeout_seconds=60.0`, which accommodated the `53.73 s` live `gemini-3.8-flash` response without `504 DEADLINE_EXCEEDED`.
- **Frontend timeout mismatch:** `frontend/src/api/client.js` defaults to `timeout: 10000` (10 s) and `frontend/src/api/chat.js` overrides `sendChatMessageRequest` to `timeout: 30000` (30 s). Because live `gemini-3.8-flash` generation took up to `53.73 s`, the frontend `30 s` timeout can abort valid requests prematurely.
- **Reverse-proxy / Gunicorn risk:** Default Gunicorn worker timeout (`30 s`) and default proxy timeouts (`30–60 s`) should be raised to `>= 90 s` in production deployment.

---

## 6. Conclusions & Recommendations

1. **Recommended default embedding provider:** **`bge` (`BAAI/bge-base-en-v1.5`)**. Both providers achieved `1.0` Recall@3, `1.0` MRR, `1.0` Top-1 Doc Accuracy, and `1.0` OOS Rejection at their optimal thresholds, while BGE was **~7.7× faster** at corpus indexing (`50.16 ms/chunk` vs `385.97 ms/chunk`), **~29.9× faster** at retrieval (`22.59 ms` vs `675.04 ms`), had a wider in-scope/out-of-scope distance margin (`0.2265` vs `0.2012`), and removes external embedding API quota failures.
2. **Recommended `RAG_MAX_DISTANCE`:** **`0.35`** when using BGE (gives `Precision@3 = 0.9792`, `Recall@3 = 1.0`, `OOS Rejection = 1.0`), vs **`0.25–0.30`** if rolling back to Gemini Embedding 2 (`0.45` leaked 30% of out-of-scope queries on Gemini).
3. **No BM25 or reranker needed:** Dense retrieval already reached `1.0` Recall@3 and `1.0` MRR on this corpus; adding BM25 or a reranker is not justified by the measurements.
4. **Production provider left unchanged:** Per Phase G rules, `backend/.env` was not modified.
