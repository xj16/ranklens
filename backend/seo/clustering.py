"""Keyword clustering with local embeddings and a TF-IDF fallback.

The goal: group a flat list of keywords / search queries into topical
clusters so a content team knows how many distinct pages to build.

Embedding strategy, best-effort and fully local:

1. If ``sentence-transformers`` (a local Hugging Face model) is installed,
   embed each keyword with it -- no network, no API key.
2. Otherwise fall back to scikit-learn TF-IDF character/word n-grams, which
   needs only ``scikit-learn`` and captures lexical similarity well for the
   short strings typical of keyword lists.
3. If even scikit-learn is missing, a tiny built-in TF-IDF + cosine
   implementation keeps the feature working with zero third-party deps.

Clustering itself is greedy agglomerative on the cosine-similarity matrix,
which is deterministic, needs no target ``k``, and is easy to reason about.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Optional

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with",
    "is", "are", "how", "what", "best", "vs", "your", "you",
}


@dataclass
class KeywordCluster:
    """A group of related keywords."""

    label: str
    keywords: list[str] = field(default_factory=list)
    size: int = 0

    def as_dict(self) -> dict:
        return {"label": self.label, "keywords": self.keywords, "size": self.size}


# ---------------------------------------------------------------------------
# tokenisation + built-in vectoriser (zero-dependency fallback)
# ---------------------------------------------------------------------------
def _tokens(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS]


def _tfidf_vectors(keywords: list[str]) -> list[dict[str, float]]:
    """Pure-Python TF-IDF sparse vectors (dict term -> weight)."""

    docs = [_tokens(k) for k in keywords]
    n = len(docs)
    df: dict[str, int] = {}
    for doc in docs:
        for term in set(doc):
            df[term] = df.get(term, 0) + 1

    vectors: list[dict[str, float]] = []
    for doc in docs:
        tf: dict[str, int] = {}
        for term in doc:
            tf[term] = tf.get(term, 0) + 1
        vec: dict[str, float] = {}
        for term, count in tf.items():
            idf = math.log((1 + n) / (1 + df[term])) + 1.0
            vec[term] = (count / max(len(doc), 1)) * idf
        # L2 normalise
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        vectors.append({t: v / norm for t, v in vec.items()})
    return vectors


def _sparse_cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(t, 0.0) for t, v in a.items())


# ---------------------------------------------------------------------------
# embedding backends
# ---------------------------------------------------------------------------
def _embed_sentence_transformers(keywords: list[str]):
    """Return an (n, d) numpy matrix or None if the backend is unavailable."""

    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except Exception:
        return None
    try:
        model = SentenceTransformer("all-MiniLM-L6-v2")
        emb = model.encode(keywords, normalize_embeddings=True,
                          show_progress_bar=False)
        return emb
    except Exception:  # pragma: no cover - model download / runtime failure
        return None


def _embed_sklearn_tfidf(keywords: list[str]):
    """TF-IDF matrix via scikit-learn, or None if it isn't installed."""

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore
    except Exception:
        return None
    try:
        vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 4),
            min_df=1,
        )
        matrix = vec.fit_transform(keywords)
        return matrix
    except Exception:  # pragma: no cover
        return None


def _cosine_matrix_dense(embeddings) -> list[list[float]]:
    """Cosine similarity from a dense numpy array (already or not normalised)."""

    import numpy as np

    arr = np.asarray(embeddings, dtype="float32")
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    unit = arr / norms
    sim = unit @ unit.T
    return sim.tolist()


def _cosine_matrix_sparse_sklearn(matrix) -> list[list[float]]:
    from sklearn.metrics.pairwise import cosine_similarity  # type: ignore

    return cosine_similarity(matrix).tolist()


def _cosine_matrix_builtin(keywords: list[str]) -> list[list[float]]:
    vecs = _tfidf_vectors(keywords)
    n = len(vecs)
    sim = [[0.0] * n for _ in range(n)]
    for i in range(n):
        sim[i][i] = 1.0
        for j in range(i + 1, n):
            s = _sparse_cosine(vecs[i], vecs[j])
            sim[i][j] = sim[j][i] = s
    return sim


def similarity_matrix(keywords: list[str], *, backend: str = "auto"):
    """Compute an NxN cosine-similarity matrix and report the backend used.

    Returns ``(matrix, backend_name)``. ``backend`` may be forced to one of
    ``"embeddings"``, ``"sklearn"`` or ``"builtin"`` (useful for tests);
    ``"auto"`` tries them in order of quality.
    """

    if backend in ("auto", "embeddings"):
        emb = _embed_sentence_transformers(keywords)
        if emb is not None:
            return _cosine_matrix_dense(emb), "embeddings"
        if backend == "embeddings":
            backend = "auto"  # requested but unavailable -> degrade

    if backend in ("auto", "sklearn"):
        matrix = _embed_sklearn_tfidf(keywords)
        if matrix is not None:
            try:
                return _cosine_matrix_sparse_sklearn(matrix), "sklearn"
            except Exception:  # pragma: no cover
                pass
        if backend == "sklearn":
            backend = "auto"

    return _cosine_matrix_builtin(keywords), "builtin"


# ---------------------------------------------------------------------------
# greedy agglomerative clustering on the similarity matrix
# ---------------------------------------------------------------------------
def _cluster_indices(sim: list[list[float]], threshold: float) -> list[list[int]]:
    """Union keywords whose similarity exceeds ``threshold`` (single-link)."""

    n = len(sim)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for i in range(n):
        for j in range(i + 1, n):
            if sim[i][j] >= threshold:
                union(i, j)

    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _label_for(keywords: list[str]) -> str:
    """Pick a representative label: the shortest keyword, or the most common term."""

    if not keywords:
        return "cluster"
    # count non-stopword terms across the cluster
    freq: dict[str, int] = {}
    for kw in keywords:
        for tok in _tokens(kw):
            freq[tok] = freq.get(tok, 0) + 1
    if freq:
        top = max(freq.items(), key=lambda kv: (kv[1], -len(kv[0])))
        if top[1] > 1:
            return top[0]
    return min(keywords, key=len)


def cluster_keywords(
    keywords: list[str],
    *,
    threshold: float = 0.35,
    backend: str = "auto",
    min_cluster_size: int = 1,
) -> tuple[list[KeywordCluster], str]:
    """Cluster ``keywords`` into topical groups.

    Returns ``(clusters, backend_name)``. Clusters are sorted largest-first.
    Duplicates and blanks are removed before clustering.
    """

    cleaned = []
    seen = set()
    for kw in keywords:
        kw = kw.strip()
        key = kw.lower()
        if kw and key not in seen:
            seen.add(key)
            cleaned.append(kw)

    if not cleaned:
        return [], "none"
    if len(cleaned) == 1:
        return [KeywordCluster(label=_label_for(cleaned), keywords=cleaned, size=1)], "single"

    sim, backend_name = similarity_matrix(cleaned, backend=backend)
    index_groups = _cluster_indices(sim, threshold)

    clusters: list[KeywordCluster] = []
    for group in index_groups:
        members = [cleaned[i] for i in group]
        if len(members) < min_cluster_size:
            continue
        clusters.append(KeywordCluster(
            label=_label_for(members),
            keywords=sorted(members),
            size=len(members),
        ))

    clusters.sort(key=lambda c: (-c.size, c.label))
    return clusters, backend_name
