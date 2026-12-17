"""Reproducible Phase G evaluation: Gemini Embedding 2 vs BAAI/bge-base-en-v1.5.

Evaluates retrieval quality (Precision@K, Recall@K, MRR, Doc Accuracy, Out-of-Scope Rejection),
cosine distance thresholds, latency breakdown, and live gemini-3.8-flash citation correctness
using verified articles in backend/app/content/*.json in isolated temporary ChromaDB stores.

Run from backend/:
    .\\venv\\Scripts\\python.exe scripts\\evaluate_phase_g.py
"""

from __future__ import annotations

import glob
import json
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from app.rag.embeddings import (
    BGE_DEFAULT_MODEL,
    BGE_DEFAULT_REVISION,
    BGE_DIMENSIONS,
    BgeEmbeddings,
    GeminiEmbeddings,
)
from app.rag.generate import (
    INSUFFICIENT_INFO_MESSAGE,
    GenerationError,
    build_user_prompt,
    generate_grounded_answer,
    load_system_prompt,
    verify_citations,
)
from app.rag.vector_store import MedicalVectorStore, get_collection_name
from app.services.rag_service import get_rag_settings

THRESHOLDS = [0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65]
TOP_K = 3


def load_verified_corpus(content_dir: Path) -> list[dict]:
    """Load the 7 verified education JSON articles into deterministic section chunks."""
    docs = []
    for doc_id, path in enumerate(sorted(content_dir.glob("*.json")), start=1):
        data = json.loads(path.read_text(encoding="utf-8"))
        refs = data.get("references") or []
        first_ref = refs[0] if refs else {}
        pub_year = int(str(data.get("last_reviewed", "2025"))[:4])
        chunks = []
        for page_num, sec in enumerate(data.get("sections", []), start=1):
            text = f"{data['title']} — {sec['heading']}\n\n{sec['body']}".strip()
            chunks.append(
                {
                    "text": text,
                    "page": page_num,
                    "chunk_index": 0,
                }
            )
        docs.append(
            {
                "document_id": doc_id,
                "slug": data["slug"],
                "title": data["title"],
                "publisher": first_ref.get("source") or "HerCycle Verified Education",
                "source_url": first_ref.get("url") or "",
                "publication_year": pub_year,
                "chunks": chunks,
            }
        )
    return docs


def index_corpus(provider: str, embeddings, chroma_dir: str, docs: list[dict], model_name: str, revision: str) -> dict:
    store = MedicalVectorStore(
        chroma_dir=chroma_dir,
        embeddings=embeddings,
        collection_name=get_collection_name(provider),
        embedding_provider=provider,
        embedding_model=model_name,
        model_revision=revision,
        embedding_dimensions=BGE_DIMENSIONS,
    )
    slug_by_doc_id = {d["document_id"]: d["slug"] for d in docs}

    t0 = time.perf_counter()
    total_chunks = 0
    for d in docs:
        res = store.upsert_chunks_batched(
            document_id=d["document_id"],
            title=d["title"],
            publisher=d["publisher"],
            source_url=d["source_url"],
            embedding_model=model_name,
            publication_year=d["publication_year"],
            chunks=d["chunks"],
            batch_size=32,
            resume=False,
        )
        total_chunks += res["stored_chunks"]
    embed_index_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "store": store,
        "slug_by_doc_id": slug_by_doc_id,
        "total_chunks": total_chunks,
        "embed_index_ms": embed_index_ms,
        "per_chunk_ms": round(embed_index_ms / max(total_chunks, 1), 2),
    }


def query_all(store: MedicalVectorStore, embeddings, questions: list[dict], slug_by_doc_id: dict) -> list[dict]:
    records = []
    for q in questions:
        t0 = time.perf_counter()
        q_vec = embeddings.embed_query(q["question"])
        embed_ms = round((time.perf_counter() - t0) * 1000, 2)

        t1 = time.perf_counter()
        raw = store._collection.query(
            query_embeddings=[q_vec],
            n_results=TOP_K,
            include=["documents", "metadatas", "distances"],
        )
        search_ms = round((time.perf_counter() - t1) * 1000, 2)

        docs_list = (raw.get("documents") or [[]])[0]
        metas_list = (raw.get("metadatas") or [[]])[0]
        dists_list = (raw.get("distances") or [[]])[0]

        hits = []
        for text, meta, dist in zip(docs_list, metas_list, dists_list):
            doc_id = meta.get("document_id")
            hits.append(
                {
                    "document_id": doc_id,
                    "slug": slug_by_doc_id.get(doc_id, ""),
                    "title": meta.get("title", ""),
                    "publisher": meta.get("publisher", ""),
                    "source_url": meta.get("source_url", ""),
                    "publication_year": meta.get("publication_year"),
                    "page": meta.get("page"),
                    "distance": round(float(dist), 4),
                    "text": text,
                }
            )
        records.append(
            {
                "id": q["id"],
                "category": q["category"],
                "question": q["question"],
                "in_scope": q["in_scope"],
                "expected_document_slugs": q["expected_document_slugs"],
                "expected_pages": q["expected_pages"],
                "embed_ms": embed_ms,
                "search_ms": search_ms,
                "retrieval_total_ms": round(embed_ms + search_ms, 2),
                "hits": hits,
            }
        )
    return records


def compute_threshold_metrics(records: list[dict], threshold: float) -> dict:
    in_scope = [r for r in records if r["in_scope"]]
    out_scope = [r for r in records if not r["in_scope"]]

    precisions = []
    recalls = []
    rrs = []
    top1_correct = 0
    any_correct = 0

    for r in in_scope:
        kept = [h for h in r["hits"] if h["distance"] <= threshold]
        expected = set(r["expected_document_slugs"])

        if kept:
            relevant_kept = sum(1 for h in kept if h["slug"] in expected)
            precisions.append(relevant_kept / len(kept))
            if kept[0]["slug"] in expected:
                top1_correct += 1
            if relevant_kept > 0:
                any_correct += 1
            rr = 0.0
            for idx, h in enumerate(kept, start=1):
                if h["slug"] in expected:
                    rr = 1.0 / idx
                    break
            rrs.append(rr)
            recalls.append(1.0 if relevant_kept > 0 else 0.0)
        else:
            precisions.append(0.0)
            recalls.append(0.0)
            rrs.append(0.0)

    rejected_out = sum(
        1 for r in out_scope if not [h for h in r["hits"] if h["distance"] <= threshold]
    )

    n_in = len(in_scope)
    n_out = len(out_scope)
    recall_k = round(sum(recalls) / n_in, 4) if n_in else 0.0
    oos_acc = round(rejected_out / n_out, 4) if n_out else 0.0
    return {
        "threshold": threshold,
        "precision_at_3": round(sum(precisions) / n_in, 4) if n_in else 0.0,
        "recall_at_3": recall_k,
        "mrr": round(sum(rrs) / n_in, 4) if n_in else 0.0,
        "top1_doc_accuracy": round(top1_correct / n_in, 4) if n_in else 0.0,
        "any_doc_accuracy": round(any_correct / n_in, 4) if n_in else 0.0,
        "oos_rejection_accuracy": oos_acc,
        "balanced_accuracy": round((recall_k + oos_acc) / 2, 4),
    }


def evaluate_live_generation(records: list[dict], threshold: float, api_key: str, chat_model: str) -> list[dict]:
    """Run live gemini-3.8-flash generation on 4 in-scope + 2 out-of-scope questions."""
    sample_ids = {"in_01", "in_05", "in_08", "in_13", "out_01", "out_10"}
    sys_prompt = load_system_prompt("en")
    results = []

    for r in records:
        if r["id"] not in sample_ids:
            continue
        kept = [h for h in r["hits"] if h["distance"] <= threshold]
        t_gen = 0.0
        if not kept:
            status = "insufficient_info"
            answer = INSUFFICIENT_INFO_MESSAGE
            sources = []
            cites_valid = True
        else:
            chunks_for_prompt = [
                {
                    "label": f"S{idx}",
                    "text": h["text"],
                    "metadata": {
                        "document_id": h["document_id"],
                        "title": h["title"],
                        "publisher": h["publisher"],
                        "source_url": h["source_url"],
                        "publication_year": h["publication_year"],
                        "page": h["page"],
                    },
                }
                for idx, h in enumerate(kept, start=1)
            ]
            user_prompt = build_user_prompt(chunks_for_prompt, r["question"])
            raw_answer = None
            last_err = None
            for attempt in range(3):
                t0 = time.perf_counter()
                try:
                    raw_answer = generate_grounded_answer(
                        api_key=api_key,
                        model=chat_model,
                        system_prompt=sys_prompt,
                        user_prompt=user_prompt,
                        timeout_seconds=60.0,
                    )
                    t_gen = round((time.perf_counter() - t0) * 1000, 2)
                    break
                except GenerationError as exc:
                    last_err = str(exc)
                    if attempt < 2 and ("503" in last_err or "504" in last_err or "timed out" in last_err.lower()):
                        time.sleep(5)
                        continue
                    break

            if raw_answer is None:
                status = f"error: {last_err}"
                sources = []
                cites_valid = False
            else:
                answer, sources, status = verify_citations(raw_answer, chunks_for_prompt)
                cited_labels = set(re.findall(r"\[(S\d+)\]", answer))
                valid_labels = {s["label"] for s in sources}
                cites_valid = bool(cited_labels) and cited_labels.issubset(valid_labels)

        results.append(
            {
                "id": r["id"],
                "in_scope": r["in_scope"],
                "status": status,
                "embed_ms": r["embed_ms"],
                "search_ms": r["search_ms"],
                "generation_ms": t_gen,
                "total_ms": round(r["retrieval_total_ms"] + t_gen, 2),
                "sources_count": len(sources),
                "citations_valid": cites_valid,
            }
        )
    return results


def main() -> None:
    app = create_app("development")
    settings = get_rag_settings(app.config)
    api_key = settings["api_key"]
    chat_model = settings["chat_model"]
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing in backend/.env")

    repo_root = Path(__file__).resolve().parent.parent.parent
    questions_data = json.loads((repo_root / "docs" / "eval" / "questions.json").read_text(encoding="utf-8"))
    questions = questions_data["questions"]
    corpus = load_verified_corpus(repo_root / "backend" / "app" / "content")

    tmp_gemini = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    tmp_bge = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)

    gemini_emb = GeminiEmbeddings(api_key=api_key, model="gemini-embedding-2", dimensions=768)
    bge_emb = BgeEmbeddings(
        model_name=BGE_DEFAULT_MODEL,
        revision=BGE_DEFAULT_REVISION,
        device="cpu",
        offline_only=True,
    )

    print("Indexing corpus with Gemini Embedding 2...")
    gem_idx = index_corpus("gemini", gemini_emb, tmp_gemini.name, corpus, "gemini-embedding-2", "none")
    print("Indexing corpus with BAAI/bge-base-en-v1.5...")
    bge_idx = index_corpus("bge", bge_emb, tmp_bge.name, corpus, BGE_DEFAULT_MODEL, BGE_DEFAULT_REVISION)

    print("Querying all 26 questions with Gemini Embedding 2...")
    gem_records = query_all(gem_idx["store"], gemini_emb, questions, gem_idx["slug_by_doc_id"])
    print("Querying all 26 questions with BAAI/bge-base-en-v1.5...")
    bge_records = query_all(bge_idx["store"], bge_emb, questions, bge_idx["slug_by_doc_id"])

    gem_sweep = [compute_threshold_metrics(gem_records, t) for t in THRESHOLDS]
    bge_sweep = [compute_threshold_metrics(bge_records, t) for t in THRESHOLDS]

    best_gem = max(gem_sweep, key=lambda x: (x["balanced_accuracy"], x["mrr"]))
    best_bge = max(bge_sweep, key=lambda x: (x["balanced_accuracy"], x["mrr"]))

    print(f"Running live {chat_model} generation checks (best thresholds: gem={best_gem['threshold']}, bge={best_bge['threshold']})...")
    gem_live = evaluate_live_generation(gem_records, best_gem["threshold"], api_key, chat_model)
    bge_live = evaluate_live_generation(bge_records, best_bge["threshold"], api_key, chat_model)

    def avg_field(items, field):
        return round(sum(x[field] for x in items) / max(len(items), 1), 2)

    output = {
        "corpus": {"documents": len(corpus), "chunks": gem_idx["total_chunks"]},
        "questions_count": {
            "total": len(questions),
            "in_scope": sum(1 for q in questions if q["in_scope"]),
            "out_of_scope": sum(1 for q in questions if not q["in_scope"]),
        },
        "indexing": {
            "gemini": {"embed_index_ms": gem_idx["embed_index_ms"], "per_chunk_ms": gem_idx["per_chunk_ms"]},
            "bge": {"embed_index_ms": bge_idx["embed_index_ms"], "per_chunk_ms": bge_idx["per_chunk_ms"]},
        },
        "retrieval_latency_ms": {
            "gemini": {
                "avg_embed_ms": avg_field(gem_records, "embed_ms"),
                "avg_search_ms": avg_field(gem_records, "search_ms"),
                "avg_total_ms": avg_field(gem_records, "retrieval_total_ms"),
            },
            "bge": {
                "avg_embed_ms": avg_field(bge_records, "embed_ms"),
                "avg_search_ms": avg_field(bge_records, "search_ms"),
                "avg_total_ms": avg_field(bge_records, "retrieval_total_ms"),
            },
        },
        "threshold_sweep": {"gemini": gem_sweep, "bge": bge_sweep},
        "best_threshold": {"gemini": best_gem, "bge": best_bge},
        "live_generation_sample": {"gemini": gem_live, "bge": bge_live},
        "per_question": {"gemini": gem_records, "bge": bge_records},
    }

    out_path = repo_root / "docs" / "eval" / "phase_g_results.json"
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nSaved reproducible results to {out_path}")
    print("Best Gemini threshold:", best_gem)
    print("Best BGE threshold:", best_bge)


if __name__ == "__main__":
    main()
