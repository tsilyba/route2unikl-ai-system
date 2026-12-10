# backend/services/programme_retrieval.py
"""
Retrieval for AI assessment generation (Student Batch 3: the RAG step). Pure except for the optional vector adapter.

Firestore is the ONLY source of programme content. Passages are cut from the CURRENT active programme records
(`title`, `short_description`, `knowledge_context`, as reviewed through the Admin module), each with a traceable
passage ID (`<program_id>#<field>:<n>`) and the SHA-256 of the programme's source text. A retriever only ORDERS those
current passages; it never supplies text.

  retrieve(fields, programmes, retriever)  for each selected interest field: the active programmes of that category
                                           (explicit mapping, services/interest_mapping), their passages ranked by
                                           relevance to the field, the top programmes and passages, and provenance.
                                           A field without any active programme is reported in `missing_fields`:
                                           nothing is invented for it.

Retrievers
  LexicalRetriever        default. Deterministic BM25 over the current passages (no model, no network).
  VectorIndexRetriever    optional, isolated ChromaDB adapter over a SEPARATE development index (never the protected
                          backend/chroma_db, which was built from the retired JSON and is never opened). Every hit is
                          checked against the current Firestore passages: an unknown passage, another programme, or a
                          content hash that differs (archived, edited or superseded record) is dropped and reported in
                          `dropped`; text always comes from Firestore. The embedding model must already be present
                          locally (backend/.cache, read only): it is never downloaded. Telemetry is disabled.

Not used for eligibility, ranking or recommendation scores: only to ground assessment questions.
"""
import hashlib
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from services import program_repository as repo

RETRIEVAL_VERSION = "programme-retrieval-v1"
RETRIEVER_ENV = "ROUTE2UNIKL_ASSESSMENT_RETRIEVER"          # "lexical" (default) or "vector"
INDEX_PATH_ENV = "ROUTE2UNIKL_RETRIEVAL_INDEX_PATH"         # the development vector index (vector retriever only)
LEXICAL, VECTOR = "lexical", "vector"
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROTECTED_INDEX_DIR = BACKEND_DIR / "chroma_db"
MODEL_DIR = BACKEND_DIR / ".cache" / "onnx_models" / "all-MiniLM-L6-v2"
MODEL_FILES = ("config.json", "model.onnx", "special_tokens_map.json", "tokenizer_config.json", "tokenizer.json",
               "vocab.txt")
SOURCE_FIELDS = ("short_description", "knowledge_context")
PASSAGE_CHARS = 320
MAX_PROGRAMMES_PER_FIELD = 4
MAX_PASSAGES_PER_PROGRAMME = 2
INDEX_COLLECTION = "route2unikl_programme_passages_dev"
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_TOKEN = re.compile(r"[a-z0-9]+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_STOPWORDS = frozenset("a an and are as at be by for from in into is it of on or the this to with your you".split())


class RetrievalUnavailable(Exception):
    """The configured retriever cannot be used (never replaced by another retriever or by invented content)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# --------------------------------------------------------------------------------------------- passages
def _clean(value: Any) -> str:
    return " ".join(_CONTROL.sub(" ", value).split()) if isinstance(value, str) else ""


def content_hash(programme: Dict[str, Any]) -> str:
    """SHA-256 of the programme text a passage can come from (changes whenever that text is edited)."""
    parts = [str(programme.get("program_id")), _clean(programme.get("title")), str(programme.get("pathway_category"))]
    parts += [_clean(programme.get(name)) for name in SOURCE_FIELDS]
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def _chunks(text: str) -> List[str]:
    chunks, current = [], ""
    for sentence in _SENTENCE.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        if current and len(current) + 1 + len(sentence) > PASSAGE_CHARS:
            chunks.append(current)
            current = ""
        current = f"{current} {sentence}".strip() if current else sentence
        while len(current) > PASSAGE_CHARS:                  # a single very long sentence
            cut = current.rfind(" ", 0, PASSAGE_CHARS)
            cut = cut if cut > 0 else PASSAGE_CHARS
            chunks.append(current[:cut].strip())
            current = current[cut:].strip()
    if current:
        chunks.append(current)
    return chunks


def programme_passages(programme: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The passages of ONE active Firestore programme record, with traceable IDs and its content hash."""
    pid = programme.get("program_id")
    digest = content_hash(programme)
    passages = []
    for name in SOURCE_FIELDS:
        for index, text in enumerate(_chunks(_clean(programme.get(name)))):
            passages.append({"passage_id": f"{pid}#{name}:{index}", "program_id": pid, "source_field": name,
                             "text": text, "content_hash": digest})
    return passages


def _tokens(text: str) -> List[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]


# --------------------------------------------------------------------------------------------- retrievers
class LexicalRetriever:
    """Okapi BM25 (k1 1.5, b 0.75) over the given passages; ties by passage ID. Deterministic."""
    method = "lexical_bm25"
    K1, B = 1.5, 0.75

    def rank(self, query: str, passages: Sequence[Dict[str, Any]]) -> Tuple[List[Tuple[Dict[str, Any], float]], List[Dict[str, Any]]]:
        docs = [_tokens(p["text"]) for p in passages]
        terms = set(_tokens(query))
        count = len(docs) or 1
        average = (sum(len(d) for d in docs) / count) or 1.0
        frequency = {t: sum(1 for d in docs if t in d) for t in terms}
        scored = []
        for passage, doc in zip(passages, docs):
            score = 0.0
            for term in terms:
                tf = doc.count(term)
                if tf:
                    idf = math.log(1 + (count - frequency[term] + 0.5) / (frequency[term] + 0.5))
                    score += idf * tf * (self.K1 + 1) / (tf + self.K1 * (1 - self.B + self.B * len(doc) / average))
            scored.append((passage, round(score, 6)))
        return sorted(scored, key=lambda ps: (-ps[1], ps[0]["passage_id"])), []


def _protected(path: Path) -> bool:
    try:
        resolved = path.resolve()
        return resolved == PROTECTED_INDEX_DIR.resolve() or PROTECTED_INDEX_DIR.resolve() in resolved.parents
    except OSError:
        return True


def local_embedding_function() -> Any:
    """The MiniLM-L6-v2 ONNX embedding function from the EXISTING local cache (read only). Never downloads."""
    if not all((MODEL_DIR / "onnx" / name).is_file() for name in MODEL_FILES):
        raise RetrievalUnavailable("embedding_model_not_available_locally")
    from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2

    class _LocalMiniLM(ONNXMiniLM_L6_V2):
        DOWNLOAD_PATH = MODEL_DIR

        def _download(self, *args: Any, **kwargs: Any) -> None:       # defence in depth: never fetch a model
            raise RetrievalUnavailable("embedding_model_download_refused")
    return _LocalMiniLM()


def _client(path: Path) -> Any:
    if _protected(path):
        raise RetrievalUnavailable("protected_index_refused")
    import chromadb
    from chromadb.config import Settings
    return chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))


def build_index(path: Any, programmes: Iterable[Dict[str, Any]], embedding_function: Any) -> int:
    """Builds (replaces) a DEVELOPMENT vector index of the given active programmes' passages at `path` (a disposable
    directory outside backend/chroma_db). Returns the number of passages indexed."""
    client = _client(Path(path))
    try:
        client.delete_collection(INDEX_COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(INDEX_COLLECTION, embedding_function=embedding_function,
                                          metadata={"hnsw:space": "cosine", "retrieval_version": RETRIEVAL_VERSION})
    passages = [p for programme in programmes if programme.get("status") == repo.STATUS_ACTIVE
                for p in programme_passages(programme)]
    if passages:
        collection.add(ids=[p["passage_id"] for p in passages], documents=[p["text"] for p in passages],
                       metadatas=[{"program_id": p["program_id"], "content_hash": p["content_hash"]} for p in passages])
    return len(passages)


class VectorIndexRetriever:
    """Orders CURRENT passages by an isolated development vector index; stale hits are dropped and reported."""
    method = "vector_minilm_chroma"

    def __init__(self, path: Any, embedding_function: Any):
        try:
            self.collection = _client(Path(path)).get_collection(INDEX_COLLECTION, embedding_function=embedding_function)
        except RetrievalUnavailable:
            raise
        except Exception:
            raise RetrievalUnavailable("vector_index_unavailable") from None

    def rank(self, query: str, passages: Sequence[Dict[str, Any]]) -> Tuple[List[Tuple[Dict[str, Any], float]], List[Dict[str, Any]]]:
        current = {p["passage_id"]: p for p in passages}
        programme_ids = sorted({p["program_id"] for p in passages})
        if not programme_ids:
            return [], []
        try:
            hits = self.collection.query(query_texts=[query], n_results=max(1, min(50, len(current) * 2)),
                                         where={"program_id": {"$in": programme_ids}})
        except Exception:
            raise RetrievalUnavailable("vector_index_query_failed") from None
        ranked, dropped, seen = [], [], set()
        for pid, metadata, distance in zip(hits["ids"][0], hits["metadatas"][0], hits["distances"][0]):
            passage = current.get(pid)
            if passage is None or (metadata or {}).get("content_hash") != passage["content_hash"]:
                dropped.append({"passage_id": pid, "program_id": (metadata or {}).get("program_id"),
                                "reason": "not_current_in_firestore"})
                continue
            seen.add(pid)
            ranked.append((passage, round(1.0 - float(distance), 6)))
        # current passages the index does not hold (new or edited since indexing) stay available, unscored, last
        ranked += [(p, 0.0) for p_id, p in sorted(current.items()) if p_id not in seen]
        return sorted(ranked, key=lambda ps: (-ps[1], ps[0]["passage_id"])), dropped


def configured_retriever() -> Any:
    """The retriever chosen by ROUTE2UNIKL_ASSESSMENT_RETRIEVER (exact values; default lexical). Raises
    RetrievalUnavailable for an unknown value or an unusable vector index (never a silent switch)."""
    choice = os.environ.get(RETRIEVER_ENV)
    if choice in (None, "", LEXICAL):
        return LexicalRetriever()
    if choice == VECTOR:
        path = os.environ.get(INDEX_PATH_ENV)
        if not path:
            raise RetrievalUnavailable("vector_index_path_missing")
        return VectorIndexRetriever(path, local_embedding_function())
    raise RetrievalUnavailable("retriever_unknown")


# --------------------------------------------------------------------------------------------- retrieval
def retrieve(fields: Sequence[str], programmes: Sequence[Dict[str, Any]], retriever: Any = None) -> Dict[str, Any]:
    """Grounding context per selected interest field from the CURRENT active programmes (see module docstring)."""
    retriever = retriever or LexicalRetriever()
    active = [p for p in programmes if p.get("status") == repo.STATUS_ACTIVE]
    context: Dict[str, Any] = {"version": RETRIEVAL_VERSION, "method": retriever.method, "source": "firestore",
                               "fields": {}, "missing_fields": [], "dropped": []}
    for field in fields:
        members = sorted((p for p in active if p.get("pathway_category") == field), key=lambda p: str(p["program_id"]))
        passages = [passage for programme in members for passage in programme_passages(programme)]
        if not members or not passages:
            context["missing_fields"].append(field)
            continue
        ranked, dropped = retriever.rank(field, passages)
        context["dropped"] += dropped
        best: Dict[str, float] = {}
        chosen: Dict[str, List[Dict[str, Any]]] = {}
        for passage, score in ranked:
            pid = passage["program_id"]
            best.setdefault(pid, score)
            if len(chosen.setdefault(pid, [])) < MAX_PASSAGES_PER_PROGRAMME:
                chosen[pid].append({"passage_id": passage["passage_id"], "text": passage["text"], "score": score})
        titles = {p["program_id"]: (_clean(p.get("title"))[:150], content_hash(p)) for p in members}
        order = sorted(best, key=lambda pid: (-best[pid], pid))[:MAX_PROGRAMMES_PER_FIELD]
        context["fields"][field] = [{"program_id": pid, "title": titles[pid][0], "content_hash": titles[pid][1],
                                     "relevance": best[pid], "passages": chosen[pid]} for pid in order]
    return context


def provenance(context: Dict[str, Any]) -> Dict[str, Any]:
    """What a session records: method, version, and per field the programme IDs, content hashes and passage IDs."""
    return {"version": context["version"], "method": context["method"], "source": context["source"],
            "missing_fields": list(context["missing_fields"]), "dropped": list(context["dropped"]),
            "fields": {field: [{"program_id": p["program_id"], "content_hash": p["content_hash"],
                                "passage_ids": [x["passage_id"] for x in p["passages"]]} for p in items]
                       for field, items in context["fields"].items()}}
