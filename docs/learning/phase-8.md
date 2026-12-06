# Phase 8 Learning Guide: PDF Ingestion (Extract, Clean, Chunk)

## What Was Built

- **KnowledgeDocument Model & Migration (`backend/app/models/document.py`):** Added `knowledge_documents` table to MySQL (`hercycle_dev`) with `file_hash` uniqueness, `page_count`, `chunk_count`, `status` (`processing` until Phase 9 adds embeddings), and `uploaded_by` (`ON DELETE SET NULL`).
- **Admin CLI & RBAC (`backend/app/cli.py`, `backend/app/utils/permissions.py`):** Added `flask create-admin` (prompting securely for password) and `@admin_required` checking `user.role == "admin"` from the database (`403` for normal users).
- **PDF Ingestion Pipeline (`backend/app/rag/`):**
  - `extract.py`: Page-by-page extraction with `pypdf`, rejecting encrypted, corrupt, or scanned PDFs.
  - `clean.py`: Joins hyphenated line breaks, strips repeated headers/footers, and collapses excess whitespace without altering medical wording.
  - `chunk.py`: Splits within each page using `RecursiveCharacterTextSplitter` (~1000 chars, 150 overlap) so every chunk preserves its exact page number.
  - `ingest.py`: Validates `%PDF-` signature, 20 MB cap, SHA-256 duplicate check, random stored filename, and cleans up files on error so no partial files remain.
- **Admin UI (`frontend/src/pages/AdminKnowledge.jsx`):** Role-gated sidebar link (`user?.role === "admin"`), upload form, document list, delete confirmation, and chunk preview.

## Obtaining Suitable Health PDFs & Reuse Terms

When sourcing real PDFs for your knowledge base:
- **World Health Organization (WHO):** Fact sheets and guidelines at `who.int` (check each document's copyright/Creative Commons CC BY-NC-SA 3.0 IGO notice).
- **U.S. Office on Women's Health (`womenshealth.gov`) & NIH MedlinePlus (`medlineplus.gov`):** U.S. federal government publications are generally public domain unless third-party copyright is noted.
- **India Ministry of Health & Family Welfare (MoHFW) / NHM:** Check the Government Open Data / publication reuse terms on each PDF.
- Always verify each PDF's license/reuse terms before uploading, and record the exact `title`, `publisher`, and `source_url`.

## 5 Viva Questions & Answers

1. **Why do we check the `%PDF-` file signature instead of trusting the `.pdf` filename extension?**
   *Answer:* Anyone can rename an `.exe` or `.txt` file to `.pdf`. Checking the magic bytes (`b"%PDF-"`) verifies the file actually starts with a PDF header.

2. **Why do we split text *within each page* instead of joining the whole PDF into one string before chunking?**
   *Answer:* Chunking per page guarantees that every chunk belongs to a single exact page number, allowing Luna AI to show accurate page citations (e.g., `Page 4`).

3. **Why do we store a SHA-256 `file_hash` in `knowledge_documents`?**
   *Answer:* Hashing the file bytes lets us detect and reject duplicate PDF uploads (`409`) even if the admin uploads the same file under a different filename.

4. **Why does `ingest.py` unlink the saved file if extraction fails?**
   *Answer:* Cleaning up on failure ensures failed, corrupt, or scanned uploads never leave orphaned files consuming disk space in `backend/storage/uploads/`.

5. **Why does `status` remain `"processing"` in Phase 8?**
   *Answer:* In Phase 8, PDFs are extracted and chunked, but embeddings and ChromaDB indexing are added in Phase 9—only then is a document `"ready"` for semantic retrieval.
