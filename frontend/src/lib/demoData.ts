// Realistic offline demo data so the Site tab is populated the moment the app
// loads — no backend, no network. A believable 8-page site with varied scores,
// issues and an internal-link structure that exhibits an orphan and a dead-end.
// The same shape the FastAPI /crawl endpoint returns, so the UI code is shared.

import { auditHtmlLocal } from "./localAudit";
import { buildLinkGraph } from "./localLinkGraph";
import type { CrawlResult } from "../types";

const ROOT = "https://demo.acme-outdoors.com";

// Each page: url, hand-written HTML (so the audit produces real signals), and
// the same-host links it points at (so the link graph is real).
const RAW: { url: string; html: string; links: string[]; depth: number }[] = [
  {
    url: `${ROOT}/`,
    depth: 0,
    links: [`${ROOT}/tents`, `${ROOT}/backpacks`, `${ROOT}/blog`, `${ROOT}/about`],
    html: `<!doctype html><html lang="en"><head>
      <title>ACME Outdoors — Quality Gear for Every Trail</title>
      <meta name="description" content="Shop tents, backpacks and hiking gear built to last. Free shipping over $75 and a lifetime warranty on every ACME product we sell.">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <link rel="canonical" href="${ROOT}/">
      <meta property="og:title" content="ACME Outdoors">
      </head><body><h1>Quality Gear for Every Trail</h1>
      ${para(420)}<h2>Featured</h2><h2>New arrivals</h2>
      <a href="/tents">Tents</a><a href="/backpacks">Backpacks</a>
      <img src="hero.jpg" alt="hikers on a ridge"></body></html>`,
  },
  {
    url: `${ROOT}/tents`,
    depth: 1,
    links: [`${ROOT}/`, `${ROOT}/tents/ultralight`, `${ROOT}/backpacks`],
    html: `<!doctype html><html lang="en"><head>
      <title>Backpacking &amp; Camping Tents | ACME Outdoors</title>
      <meta name="description" content="Ultralight and family tents rated for every season. Compare weight, capacity and pack size to find the right shelter for your next trip.">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <link rel="canonical" href="${ROOT}/tents">
      </head><body><h1>Tents</h1>${para(510)}<h2>Ultralight</h2><h2>Family</h2>
      <img src="tent1.jpg" alt="two-person tent"><img src="tent2.jpg"></body></html>`,
  },
  {
    url: `${ROOT}/tents/ultralight`,
    depth: 2,
    links: [`${ROOT}/tents`],
    html: `<!doctype html><html lang="en"><head>
      <title>Ultralight Tents Under 2lbs</title>
      <meta name="viewport" content="width=device-width, initial-scale=1">
      </head><body><h1>Ultralight Tents</h1>${para(180)}
      <img src="ul.jpg"></body></html>`,
  },
  {
    url: `${ROOT}/backpacks`,
    depth: 1,
    links: [`${ROOT}/`, `${ROOT}/tents`],
    html: `<!doctype html><html lang="en"><head>
      <title>Hiking Backpacks &amp; Daypacks | ACME Outdoors</title>
      <meta name="description" content="From 20L daypacks to 65L expedition haulers, our backpacks balance comfort, capacity and durability for hikers of every level.">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <link rel="canonical" href="${ROOT}/backpacks">
      <meta property="og:title" content="Backpacks">
      </head><body><h1>Backpacks</h1>${para(640)}<h2>Daypacks</h2>
      <h2>Multi-day</h2><h2>Sizing guide</h2></body></html>`,
  },
  {
    url: `${ROOT}/blog`,
    depth: 1,
    links: [`${ROOT}/`, `${ROOT}/blog/trail-food`],
    html: `<!doctype html><html lang="en"><head>
      <title>The ACME Trail Journal</title>
      <meta name="description" content="Gear reviews, trip reports and practical advice from the ACME field team and the wider hiking community.">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      </head><body><h1>Trail Journal</h1>${para(300)}<h2>Latest posts</h2>
      <img src="blog.jpg"></body></html>`,
  },
  {
    url: `${ROOT}/blog/trail-food`,
    depth: 2,
    links: [],
    html: `<!doctype html><html lang="en"><head>
      <title>Best Backpacking Meals: A Field-Tested Guide</title>
      <meta name="description" content="Twelve lightweight, calorie-dense meals our team actually eats on the trail — with prep tips, weights and where to buy each one.">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <link rel="canonical" href="${ROOT}/blog/trail-food">
      </head><body><h1>Best Backpacking Meals</h1>${para(820)}
      <h2>Breakfast</h2><h2>Dinner</h2><h2>Snacks</h2></body></html>`,
  },
  {
    url: `${ROOT}/about`,
    depth: 1,
    links: [`${ROOT}/`],
    html: `<!doctype html><html><head><title>About</title></head>
      <body><h1>About ACME</h1><h1>Our story</h1>${para(90)}
      <img src="team.jpg"><img src="warehouse.jpg"><img src="founder.jpg">
      </body></html>`,
  },
  {
    // orphan: no internal page links here (unreachable by crawl link-following)
    url: `${ROOT}/legacy-promo`,
    depth: 3,
    links: [`${ROOT}/`],
    html: `<!doctype html><html><head>
      <title>Spring Promo</title>
      <meta name="robots" content="noindex">
      </head><body><h1>Spring Promo</h1>${para(120)}</body></html>`,
  },
];

function para(words: number): string {
  const w = "gear trail hike pack weight comfort durable lightweight season shelter".split(" ");
  const out: string[] = [];
  for (let i = 0; i < words; i++) out.push(w[i % w.length]);
  return `<p>${out.join(" ")}</p>`;
}

export function demoCrawl(): CrawlResult {
  const pages = RAW.map((p) => {
    const audit = auditHtmlLocal(p.html, p.url);
    return { ...audit, depth: p.depth };
  });
  const graph = buildLinkGraph(
    RAW.map((p) => ({ url: p.url, links: p.links, depth: p.depth })),
    ROOT
  );
  const scores = pages.map((p) => p.score);
  return {
    start_url: ROOT,
    pages_crawled: pages.length,
    average_score:
      Math.round((scores.reduce((a, b) => a + b, 0) / scores.length) * 10) / 10,
    pages,
    link_graph: graph,
  };
}

// A short synthetic score-history so the trend line has something to draw in
// the demo (five prior crawls trending up as the site is improved).
export function demoHistory(latest: number): { label: string; score: number }[] {
  const base = [latest - 14, latest - 11, latest - 6, latest - 3, latest];
  return base.map((s, i) => ({
    label: `#${i + 1}`,
    score: Math.max(0, Math.min(100, Math.round(s))),
  }));
}

export { RAW as DEMO_RAW_PAGES, ROOT as DEMO_ROOT };
