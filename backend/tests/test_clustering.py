"""Offline tests for keyword clustering. Forces the builtin backend so the
suite never needs sentence-transformers or scikit-learn to be installed."""

from seo.clustering import (cluster_keywords, similarity_matrix)

KEYWORDS = [
    "best running shoes",
    "top running shoes for men",
    "running shoes review",
    "how to bake sourdough bread",
    "sourdough bread recipe",
    "sourdough starter guide",
    "electric car charging stations",
    "ev charging near me",
]


def test_similarity_matrix_shape_and_diagonal():
    sim, backend = similarity_matrix(KEYWORDS, backend="builtin")
    assert backend == "builtin"
    assert len(sim) == len(KEYWORDS)
    for i in range(len(KEYWORDS)):
        assert abs(sim[i][i] - 1.0) < 1e-6
        assert len(sim[i]) == len(KEYWORDS)


def test_clusters_group_related_keywords():
    clusters, backend = cluster_keywords(KEYWORDS, backend="builtin", threshold=0.2)
    # We expect roughly three topics: running shoes, sourdough, EV charging.
    assert 2 <= len(clusters) <= 5

    def cluster_of(term):
        for c in clusters:
            if any(term in k for k in c.keywords):
                return frozenset(c.keywords)
        return frozenset()

    running = cluster_of("running shoes")
    sourdough = cluster_of("sourdough")
    assert "best running shoes" in running
    assert "top running shoes for men" in running
    assert running.isdisjoint(sourdough)
    assert any("sourdough bread recipe" in k for k in sourdough)


def test_duplicates_and_blanks_removed():
    clusters, _ = cluster_keywords(
        ["seo tips", "seo tips", "  ", "SEO TIPS", "seo audit"],
        backend="builtin",
    )
    all_kw = [k for c in clusters for k in c.keywords]
    # "seo tips" / "SEO TIPS" collapse to a single entry
    assert sum(1 for k in all_kw if k.lower() == "seo tips") == 1


def test_single_keyword():
    clusters, backend = cluster_keywords(["lonely keyword"], backend="builtin")
    assert len(clusters) == 1
    assert clusters[0].size == 1
    assert backend == "single"


def test_empty_input():
    clusters, backend = cluster_keywords([], backend="builtin")
    assert clusters == []
    assert backend == "none"


def test_clusters_sorted_largest_first():
    clusters, _ = cluster_keywords(KEYWORDS, backend="builtin", threshold=0.2)
    sizes = [c.size for c in clusters]
    assert sizes == sorted(sizes, reverse=True)


def test_auto_backend_degrades_gracefully():
    # In CI without the heavy libs, "auto" must still return a valid result.
    clusters, backend = cluster_keywords(KEYWORDS, backend="auto", threshold=0.2)
    assert backend in {"embeddings", "sklearn", "builtin"}
    assert len(clusters) >= 1
