"""Retrieval-augmented context for notes generation.

When a lecture is created, every slide and every previous-year question (PYQ)
is stored as one chunk with an embedding in Supabase (pgvector). When notes are
generated, the lecture's chunk summaries are used as queries, and only the
slides and questions that best match what was said are put into the prompt.
"""
import re
import threading

EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # 384-dim
MAX_CHUNK_CHARS = 1200   # long slides / question blocks are split to this size
MAX_QUERIES = 60         # summaries used as retrieval queries (evenly spaced)
TOP_SLIDES = 6
TOP_PYQS = 4

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer
                print("Loading embedding model...")
                _model = SentenceTransformer(EMBED_MODEL, device="cpu")
                print("Embedding model loaded.")
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    vecs = _get_model().encode(texts, normalize_embeddings=True, batch_size=32)
    return [[round(float(x), 6) for x in v] for v in vecs]


# ── Chunking ──────────────────────────────────────────

def _split_long(text: str, limit: int = MAX_CHUNK_CHARS) -> list[str]:
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    parts, cur = [], ""
    for sent in re.split(r"(?<=[.!?])\s+", text):
        if cur and len(cur) + len(sent) + 1 > limit:
            parts.append(cur.strip())
            cur = ""
        cur += sent + " "
    if cur.strip():
        parts.append(cur.strip())
    # a single very long sentence
    return [p[i:i + limit] for p in parts for i in range(0, len(p), limit)]


def chunk_slides(slide_texts: list[str]) -> list[dict]:
    """One chunk per non-empty slide, labelled with its slide number."""
    chunks = []
    for n, text in enumerate(slide_texts, start=1):
        for piece in _split_long(" ".join(text.split())):
            chunks.append({"source": "slide", "position": n, "content": f"Slide {n}: {piece}"})
    return chunks


_QUESTION_START = re.compile(r"(?m)^\s*(?:Q(?:uestion)?\s*\.?\s*\d+|\d{1,2}\s*[.)])\s*")


def chunk_pyq(pyq_text: str) -> list[dict]:
    """Split a question paper into individual questions; fall back to paragraphs."""
    text = pyq_text.replace("\r", "")
    starts = [m.start() for m in _QUESTION_START.finditer(text)]
    if len(starts) >= 2:
        blocks = [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]
    else:
        blocks = [b for b in re.split(r"\n\s*\n", text)]
    chunks = []
    for block in blocks:
        for piece in _split_long(" ".join(block.split())):
            if len(piece) >= 15:
                chunks.append({"source": "pyq", "position": len(chunks) + 1, "content": piece})
    return chunks


# ── Indexing and retrieval ────────────────────────────

def index_lecture(lecture_id: str, subject_id: str, slide_texts: list[str], pyq_text: str) -> int:
    """Embed and store the lecture's slides and questions. Returns chunk count."""
    from database import insert_chunks
    chunks = chunk_slides(slide_texts) + chunk_pyq(pyq_text or "")
    if not chunks:
        return 0
    vectors = embed([c["content"] for c in chunks])
    rows = [{**c, "lecture_id": lecture_id, "subject_id": subject_id, "embedding": v}
            for c, v in zip(chunks, vectors)]
    insert_chunks(rows)
    return len(rows)


def _spread(items: list[str], limit: int) -> list[str]:
    if len(items) <= limit:
        return items
    step = len(items) / limit
    return [items[int(i * step)] for i in range(limit)]


def retrieve_context(lecture_id: str, summaries: list[str]) -> dict | None:
    """Return the slides and questions that best match the lecture so far, or
    None when the lecture has no indexed chunks (e.g. created before RAG)."""
    from database import match_chunks
    queries = _spread([s for s in summaries if s.strip()], MAX_QUERIES)
    if not queries:
        return None
    q_vecs = embed(queries)
    slides = match_chunks(q_vecs, lecture_id, "slide", TOP_SLIDES)
    pyqs = match_chunks(q_vecs, lecture_id, "pyq", TOP_PYQS)
    if not slides and not pyqs:
        return None
    slides.sort(key=lambda c: c["position"])  # keep lecture order in the prompt
    return {"slides": slides, "pyqs": pyqs}


def format_context(ctx: dict) -> str:
    out = ""
    if ctx["slides"]:
        out += "\n\nRELEVANT SLIDES (retrieved from the lecture's slide deck):\n"
        out += "\n".join(f"- {c['content']}" for c in ctx["slides"])
    if ctx["pyqs"]:
        out += "\n\nRELEVANT PREVIOUS YEAR EXAM QUESTIONS (retrieved):\n"
        out += "\n".join(f"- {c['content']}" for c in ctx["pyqs"])
    return out
