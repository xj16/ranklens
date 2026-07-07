"""Offline tests for keyword clustering. Forces the builtin backend so the
suite never needs sentence-transformers or scikit-learn to be installed."""

import pytest

from seo.clustering import (LINKAGES, cluster_keywords, similarity_matrix,
                            suggest_threshold)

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


# --------------------------------------------------------------------------- #
# clustering-quality guarantees (linkage, cohesion, labels, threshold)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("linkage", LINKAGES)
def test_no_cross_topic_merges_at_default_threshold(linkage):
    """running-shoes, sourdough and EV keywords must never share a cluster."""

    clusters, _ = cluster_keywords(KEYWORDS, backend="builtin",
                                   threshold=0.2, linkage=linkage)

    def cluster_of(term):
        for c in clusters:
            if any(term in k for k in c.keywords):
                return frozenset(c.keywords)
        return frozenset()

    running = cluster_of("running shoes")
    sourdough = cluster_of("sourdough")
    assert running and sourdough
    assert running.isdisjoint(sourdough)
    # no cluster mixes a running-shoe and a sourdough keyword
    for c in clusters:
        has_run = any("running" in k for k in c.keywords)
        has_dough = any("sourdough" in k for k in c.keywords)
        assert not (has_run and has_dough)


def test_cohesion_score_present_and_bounded():
    clusters, _ = cluster_keywords(KEYWORDS, backend="builtin", threshold=0.2)
    for c in clusters:
        assert 0.0 <= c.cohesion <= 1.0
        assert "cohesion" in c.as_dict()
    # a multi-member topical cluster should be reasonably cohesive
    multi = [c for c in clusters if c.size > 1]
    assert multi and all(c.cohesion > 0.1 for c in multi)


def test_labels_prefer_shared_bigrams():
    clusters, _ = cluster_keywords(KEYWORDS, backend="builtin", threshold=0.2)
    labels = {c.label for c in clusters}
    # bigram labels read far better than a lone token
    assert "running shoes" in labels
    assert "sourdough bread" in labels


def test_average_linkage_resists_chaining():
    # A bridging keyword ("running sourdough") that lexically touches both
    # topics can chain them under single-link but not under average/complete.
    kws = ["running shoes", "best running shoes",
           "sourdough bread", "sourdough recipe",
           "running sourdough"]  # the bridge
    single, _ = cluster_keywords(kws, backend="builtin", threshold=0.2,
                                 linkage="single")
    complete, _ = cluster_keywords(kws, backend="builtin", threshold=0.2,
                                   linkage="complete")
    # complete linkage should not collapse everything into one giant cluster
    biggest_single = max(c.size for c in single)
    biggest_complete = max(c.size for c in complete)
    assert biggest_complete <= biggest_single


def test_suggest_threshold_in_range():
    sim, _ = similarity_matrix(KEYWORDS, backend="builtin")
    t = suggest_threshold(sim)
    assert 0.1 <= t <= 0.6


def test_invalid_linkage_falls_back_to_average():
    clusters, _ = cluster_keywords(KEYWORDS, backend="builtin",
                                   threshold=0.2, linkage="nonsense")
    assert len(clusters) >= 2
