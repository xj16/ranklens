"""Generate the frontend parity fixtures from the authoritative Python engine.

The TypeScript engine mirrors (``localAudit.ts``, ``localCluster.ts``,
``localLinkGraph.ts``, ``localBrief.ts``) claim to reproduce the Python engine's
output. This script emits the ground-truth results into
``frontend/src/lib/__tests__/parity.fixtures.json``; the Vitest parity suite then
asserts the browser code matches. Regenerate with::

    python tests/generate_parity_fixtures.py

Run it whenever the Python engine's scoring / clustering behaviour changes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# make the ``seo`` package importable when run as a standalone script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from seo.audit import audit_html  # noqa: E402
from seo.clustering import (cluster_keywords, similarity_matrix,  # noqa: E402
                            suggest_threshold)
from seo.linkgraph import build_link_graph  # noqa: E402

OUT = (Path(__file__).resolve().parent.parent.parent
       / "frontend" / "src" / "lib" / "__tests__" / "parity.fixtures.json")

AUDIT_CASES = {
    "good": (
        '<!doctype html><html lang="en"><head>'
        '<title>A Reasonable SEO Title For The Test</title>'
        '<meta name="description" content="' + ("x" * 120) + '">'
        '<meta name="viewport" content="width=device-width">'
        '<link rel="canonical" href="https://x.com/">'
        '<meta property="og:title" content="x"></head>'
        '<body><h1>Hello</h1><h2>Sub</h2><p>'
        + " ".join(["word"] * 400) + "</p></body></html>",
        "https://x.com/",
    ),
    "bad": (
        "<html><head><title>Tips</title></head><body>"
        "<h1>A</h1><h1>B</h1><p>short</p><img src=x></body></html>",
        "",
    ),
    "noindex": (
        '<html lang="en"><head>'
        "<title>Blocked Page Title Here For Testing OK</title>"
        '<meta name="robots" content="noindex"></head>'
        "<body><h1>x</h1></body></html>",
        "",
    ),
}

KEYWORDS = [
    "best running shoes", "top running shoes for men", "running shoes review",
    "how to bake sourdough bread", "sourdough bread recipe",
    "sourdough starter guide", "electric car charging stations",
    "ev charging near me",
]

LINK_PAGES = [
    {"url": "https://ex.com/", "links": ["https://ex.com/a", "https://ex.com/b"], "depth": 0},
    {"url": "https://ex.com/a", "links": ["https://ex.com/b"], "depth": 1},
    {"url": "https://ex.com/b", "links": [], "depth": 1},
    {"url": "https://ex.com/orphan", "links": ["https://ex.com/a"], "depth": 2},
]


def build() -> dict:
    audit_out = {}
    for name, (html, url) in AUDIT_CASES.items():
        a = audit_html(html, url)
        audit_out[name] = {
            "html": html, "url": url, "score": a.score,
            "word_count": a.word_count,
            "issue_codes": sorted(i.code for i in a.issues),
            "h1": a.h1, "h2": a.h2,
            "images_missing_alt": a.images_missing_alt,
            "links_internal": a.links_internal,
            "links_external": a.links_external,
        }

    cluster_out = {}
    for linkage in ("single", "average", "complete"):
        cl, _ = cluster_keywords(KEYWORDS, backend="builtin", threshold=0.2,
                                 linkage=linkage)
        cluster_out[linkage] = [
            {"label": c.label, "keywords": c.keywords, "size": c.size,
             "cohesion": round(c.cohesion, 3)}
            for c in cl
        ]
    sim, _ = similarity_matrix(KEYWORDS, backend="builtin")

    g = build_link_graph(LINK_PAGES, "https://ex.com/")

    return {
        "audit": audit_out,
        "clustering": cluster_out,
        "clustering_meta": {
            "keywords": KEYWORDS,
            "suggested_threshold": suggest_threshold(sim),
        },
        "linkgraph": {
            "pages": LINK_PAGES,
            "root": "https://ex.com/",
            "expected": g.as_dict(),
        },
    }


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Always write LF newlines + a trailing newline so the file is byte-identical
    # regardless of the OS it's generated on (the CI drift check compares bytes).
    OUT.write_text(json.dumps(build(), indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"Wrote {OUT}")
