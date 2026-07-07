// Unit tests for the browser engine behaviours beyond raw Python parity:
// cluster labels/cohesion, competitor-aware briefs, and the demo dataset that
// powers the static Site tab.

import { describe, expect, it } from "vitest";
import { clusterKeywordsLocal, clusterKeywordsLocalFull } from "../localCluster";
import { draftBriefLocal } from "../localBrief";
import { demoCrawl, demoHistory } from "../demoData";
import type { PageAudit } from "../../types";

describe("localCluster", () => {
  it("dedupes and drops blanks", () => {
    const clusters = clusterKeywordsLocal(["seo tips", "SEO TIPS", "  ", "seo audit"]);
    const all = clusters.flatMap((c) => c.keywords);
    expect(all.filter((k) => k.toLowerCase() === "seo tips")).toHaveLength(1);
  });

  it("prefers bigram labels", () => {
    const out = clusterKeywordsLocalFull(
      ["running shoes", "best running shoes", "running shoes review"],
      0.15
    );
    expect(out.clusters[0].label).toBe("running shoes");
  });

  it("reports a bounded cohesion score", () => {
    const out = clusterKeywordsLocalFull(
      ["a b", "a b c", "z y"],
      0.2
    );
    out.clusters.forEach((c) => {
      expect(c.cohesion).toBeGreaterThanOrEqual(0);
      expect(c.cohesion).toBeLessThanOrEqual(1);
    });
  });

  it("handles empty and single inputs", () => {
    expect(clusterKeywordsLocal([])).toHaveLength(0);
    const one = clusterKeywordsLocal(["solo"]);
    expect(one).toHaveLength(1);
    expect(one[0].size).toBe(1);
  });
});

describe("draftBriefLocal", () => {
  it("uses the default word count with no competitors", () => {
    const b = draftBriefLocal("home composting", ["compost bin"]);
    expect(b.target_word_count).toBe(1200);
    expect(b.outline.length).toBeGreaterThanOrEqual(5);
  });

  it("scales the word count from competitor audits", () => {
    const comp: PageAudit = {
      url: "https://a.com",
      title: "Kettlebell Guide",
      meta_description: null,
      canonical: null,
      meta_robots: null,
      h1: [],
      h2: ["Kettlebell Swings", "Turkish Getups"],
      word_count: 1800,
      images_total: 0,
      images_missing_alt: 0,
      links_internal: 0,
      links_external: 0,
      has_viewport: false,
      lang: null,
      structured_data: false,
      open_graph: false,
      score: 80,
      issues: [],
    };
    const b = draftBriefLocal("kettlebell workout", [], [comp]);
    expect(b.target_word_count).toBeGreaterThan(1200);
    expect(b.key_terms.some((t) => t.includes("kettlebell"))).toBe(true);
    expect(b.markdown).toContain(`~${b.target_word_count} words`);
  });
});

describe("demo data", () => {
  it("produces a populated multi-page crawl with an orphan and a dead-end", () => {
    const c = demoCrawl();
    expect(c.pages_crawled).toBeGreaterThanOrEqual(6);
    expect(c.average_score).not.toBeNull();
    expect(c.link_graph!.orphan_count).toBeGreaterThanOrEqual(1);
    expect(c.link_graph!.dead_end_count).toBeGreaterThanOrEqual(1);
    // PageRank vector is normalised
    const total = c.link_graph!.nodes.reduce((a, n) => a + n.pagerank, 0);
    expect(total).toBeCloseTo(1, 2);
  });

  it("builds a history series ending at the latest score", () => {
    const h = demoHistory(72);
    expect(h[h.length - 1].score).toBe(72);
    expect(h.length).toBe(5);
  });
});
