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

Clustering is agglomerative on the cosine-similarity matrix and supports
three **linkage** strategies, chosen at call time:

* ``single``   -- fast greedy union-find (the historical behaviour). Prone to
  *chaining*: one bridging keyword can merge two otherwise-distinct topics.
* ``average``  -- merge two clusters only when their *mean* pairwise
  similarity clears the threshold. Resists chaining; the default.
* ``complete`` -- merge only when *every* cross-pair clears the threshold.
  The strictest option, yielding tight clusters.

Every result also carries a **cohesion** score (mean intra-cluster
similarity, a silhouette-style proxy) so callers can tell a crisp topic from a
loose grab-bag, and a data-driven :func:`suggest_threshold` helper picks a cut
from the similarity distribution when the caller has no opinion.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Optional

LINKAGES = ("single", "average", "complete")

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
    cohesion: float = 0.0  # mean intra-cluster cosine similarity, 0..1

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "keywords": self.keywords,
            "size": self.size,
            "cohesion": round(self.cohesion, 3),
        }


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
# agglomerative clustering on the similarity matrix (3 linkage strategies)
# ---------------------------------------------------------------------------
def _cluster_single_link(sim: list[list[float]], threshold: float) -> list[list[int]]:
    """Union keywords whose pairwise similarity exceeds ``threshold``.

    O(n^2) union-find. Fast, but a single bridging pair can chain two topics
    into one -- that is exactly the failure mode the average/complete linkages
    below guard against.
    """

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
    # deterministic order: by smallest member index
    return sorted((sorted(g) for g in groups.values()), key=lambda g: g[0])


def _linkage_score(a: list[int], b: list[int], sim: list[list[float]],
                   linkage: str) -> float:
    """Similarity between two clusters under ``average`` or ``complete`` linkage."""

    if linkage == "complete":
        return min(sim[i][j] for i in a for j in b)
    # average
    total = sum(sim[i][j] for i in a for j in b)
    return total / (len(a) * len(b))


def _cluster_agglomerative(sim: list[list[float]], threshold: float,
                          linkage: str) -> list[list[int]]:
    """Bottom-up agglomerative clustering with average/complete linkage.

    Repeatedly merges the two closest clusters while their linkage similarity
    is >= ``threshold``. Deterministic: ties break on the lowest member index.
    """

    n = len(sim)
    clusters: list[list[int]] = [[i] for i in range(n)]

    while len(clusters) > 1:
        best = -1.0
        best_pair: Optional[tuple[int, int]] = None
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                score = _linkage_score(clusters[i], clusters[j], sim, linkage)
                if score > best:
                    best = score
                    best_pair = (i, j)
        if best_pair is None or best < threshold:
            break
        i, j = best_pair
        clusters[i] = sorted(clusters[i] + clusters[j])
        clusters.pop(j)

    return sorted(clusters, key=lambda g: g[0])


def _cluster_indices(sim: list[list[float]], threshold: float,
                    linkage: str = "average") -> list[list[int]]:
    if linkage == "single":
        return _cluster_single_link(sim, threshold)
    return _cluster_agglomerative(sim, threshold, linkage)


def _cohesion(members: list[int], sim: list[list[float]]) -> float:
    """Mean pairwise intra-cluster similarity (a silhouette-style proxy)."""

    if len(members) < 2:
        return 1.0
    pairs = [sim[i][j] for a, i in enumerate(members)
             for j in members[a + 1:]]
    return sum(pairs) / len(pairs) if pairs else 1.0


def suggest_threshold(sim: list[list[float]]) -> float:
    """Suggest a similarity cut from the off-diagonal distribution.

    Uses the mean + one standard deviation of all pairwise similarities,
    clamped to a sane range. Different embedding backends produce very
    different similarity spreads, so a fixed default over-/under-merges; this
    adapts the cut to the data actually in front of it.
    """

    n = len(sim)
    vals = [sim[i][j] for i in range(n) for j in range(i + 1, n)]
    if not vals:
        return 0.35
    mean = sum(vals) / len(vals)
    var = sum((v - mean) ** 2 for v in vals) / len(vals)
    cut = mean + math.sqrt(var)
    return max(0.1, min(0.6, round(cut, 3)))


def _label_for(keywords: list[str]) -> str:
    """Generate a 1-3 word cluster label from the most representative phrase.

    Prefers a shared bigram (e.g. "running shoes") when the cluster agrees on
    one; otherwise falls back to the most frequent significant token, then to
    the shortest keyword. Multi-word labels read far better than a lone token.
    """

    if not keywords:
        return "cluster"

    token_lists = [_tokens(kw) for kw in keywords]

    # 1) most common shared bigram across members
    bigram_freq: dict[str, int] = {}
    for toks in token_lists:
        for a, b in zip(toks, toks[1:]):
            bigram_freq[f"{a} {b}"] = bigram_freq.get(f"{a} {b}", 0) + 1
    if bigram_freq:
        top_bg, cnt = max(bigram_freq.items(), key=lambda kv: (kv[1], -len(kv[0])))
        if cnt >= 2:
            return top_bg

    # 2) most common significant token
    freq: dict[str, int] = {}
    for toks in token_lists:
        for tok in toks:
            freq[tok] = freq.get(tok, 0) + 1
    if freq:
        top, cnt = max(freq.items(), key=lambda kv: (kv[1], -len(kv[0])))
        if cnt > 1:
            return top

    # 3) fall back to the shortest keyword
    return min(keywords, key=len)


def cluster_keywords(
    keywords: list[str],
    *,
    threshold: float = 0.35,
    backend: str = "auto",
    linkage: str = "average",
    min_cluster_size: int = 1,
) -> tuple[list[KeywordCluster], str]:
    """Cluster ``keywords`` into topical groups.

    Returns ``(clusters, backend_name)``. Clusters are sorted largest-first.
    Duplicates and blanks are removed before clustering. ``linkage`` selects
    the merge strategy (``"average"`` by default -- resists topic chaining;
    ``"single"`` for the fast historical behaviour; ``"complete"`` for the
    tightest clusters). Each cluster reports a ``cohesion`` score.
    """

    if linkage not in LINKAGES:
        linkage = "average"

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
        return [KeywordCluster(label=_label_for(cleaned), keywords=cleaned,
                               size=1, cohesion=1.0)], "single"

    sim, backend_name = similarity_matrix(cleaned, backend=backend)
    index_groups = _cluster_indices(sim, threshold, linkage=linkage)

    clusters: list[KeywordCluster] = []
    for group in index_groups:
        if len(group) < min_cluster_size:
            continue
        members = [cleaned[i] for i in group]
        clusters.append(KeywordCluster(
            label=_label_for(members),
            keywords=sorted(members),
            size=len(members),
            cohesion=_cohesion(group, sim),
        ))

    clusters.sort(key=lambda c: (-c.size, c.label))
    return clusters, backend_name
