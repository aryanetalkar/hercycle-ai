"""Page-preserving text chunking (character-based for Gemini, token-based for BGE)."""

from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_pages(
    pages: list[dict],
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
) -> list[dict]:
    """Split each page independently by character count so page citations stay exact."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    chunks: list[dict] = []

    for p in pages:
        page_num = p["page"]
        pieces = splitter.split_text(p["text"])
        for idx, text in enumerate(pieces):
            stripped = text.strip()
            if stripped:
                chunks.append(
                    {
                        "page": page_num,
                        "chunk_index": idx,
                        "text": stripped,
                    }
                )

    return chunks


def chunk_pages_by_tokens(
    pages: list[dict],
    tokenizer,
    target_tokens: int = 350,
    overlap_tokens: int = 50,
    max_tokens: int = 512,
) -> list[dict]:
    """Split each page using the embedding model's tokenizer, never exceeding max_tokens."""
    def _token_len(text: str) -> int:
        return len(tokenizer(text, add_special_tokens=False, truncation=False)["input_ids"])

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=target_tokens,
        chunk_overlap=overlap_tokens,
        length_function=_token_len,
    )
    chunks: list[dict] = []

    for p in pages:
        page_num = p["page"]
        pieces = splitter.split_text(p["text"])
        chunk_idx = 0
        for piece in pieces:
            stripped = piece.strip()
            if not stripped:
                continue
            if _token_len(stripped) <= max_tokens:
                chunks.append({"page": page_num, "chunk_index": chunk_idx, "text": stripped})
                chunk_idx += 1
            else:
                # Hard-split oversized unbroken spans by token IDs rather than truncating
                ids = tokenizer(stripped, add_special_tokens=False, truncation=False)["input_ids"]
                step = max(1, target_tokens - overlap_tokens)
                for start in range(0, len(ids), step):
                    sub_text = tokenizer.decode(ids[start : start + target_tokens], skip_special_tokens=True).strip()
                    if sub_text:
                        chunks.append({"page": page_num, "chunk_index": chunk_idx, "text": sub_text})
                        chunk_idx += 1

    return chunks
