# Phase 9 Learning Guide: Embeddings, ChromaDB & Grounded RAG

## What Are Embeddings and Semantic Search?

- **Embeddings:** An embedding model (`gemini-embedding-2`) converts a paragraph of text into a list of numbers (here, 768 numbers) that capture its meaning. Two texts with similar meanings—such as *"period cramps"* and *"menstrual pain"*—produce vectors that point in nearly the same direction.
- **Cosine Distance:** To search, we embed the user's question and measure the angle (cosine distance) between the question vector and every stored chunk vector in ChromaDB. Smaller distance = closer meaning.
- **Distance Threshold (`RAG_MAX_DISTANCE`):** If even the closest chunk is farther away than `RAG_MAX_DISTANCE`, the question is out of scope, so Luna refuses to guess instead of hallucinating.

## What Was Built

- **`embeddings.py`:** LangChain `Embeddings` wrapper around `google-genai` wrapping each chunk in its own `Content` object, asserting 1 vector per chunk, and retrying rate limits with backoff.
- **`vector_store.py`:** Persistent ChromaDB `medical_knowledge` collection (telemetry off, cosine distance, deterministic `doc{id}-p{page}-c{index}` IDs).
- **`safety.py`:** Deterministic emergency rules (heavy bleeding, fainting, severe pain, pregnancy + pain/bleeding, fever + tampon, self-harm) running before any AI call.
- **`retrieve.py`, `generate.py`, `rag_service.py`:** Top-6 retrieval, distance filtering (keep <= 4), prompt isolation, Gemini generation, and backend citation verification.
- **Admin Endpoints & UI:** `POST /admin/documents/{id}/reindex`, `POST /admin/retrieval-test`, vector cleanup on `DELETE`, and the Retrieval Test panel on `AdminKnowledge.jsx`.

## 5 Viva Questions & Answers

1. **Why do we wrap each text in its own `Content` object when calling `gemini-embedding-2`?**
   *Answer:* Passing a plain list of strings can cause the SDK to merge them into a single vector. Wrapping each chunk in its own `Content` object and asserting `len(vectors) == len(texts)` guarantees one vector per chunk.

2. **Why does `safety.py` run before retrieval and Gemini generation?**
   *Answer:* Urgent symptoms (like heavy bleeding or self-harm) must never wait for an LLM or risk being softened—deterministic rules immediately return emergency guidance (112).

3. **How does backend citation verification prevent hallucinated sources?**
   *Answer:* `verify_citations()` strips any `[Sn]` marker that doesn't match a retrieved chunk, replaces uncited medical answers with `INSUFFICIENT_INFO_MESSAGE`, and builds source cards solely from stored Chroma metadata.

4. **Why is `anonymized_telemetry=False` set on ChromaDB?**
   *Answer:* Disabling telemetry prevents background usage pings and keeps the local vector store self-contained.

5. **Why does deleting a document also delete its vectors in ChromaDB?**
   *Answer:* If vectors remained after deleting the MySQL row and PDF, Luna AI could still retrieve and cite a removed document.
