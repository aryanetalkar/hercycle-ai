"""Page-preserving text chunking using RecursiveCharacterTextSplitter."""

from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_pages(
    pages: list[dict],
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
) -> list[dict]:
    """Split each page independently so every chunk keeps its exact page number."""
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
