"""Offline tests for the on-page SEO auditor."""

from seo.audit import (META_MAX, TITLE_MAX, TITLE_MIN, audit_html)

GOOD_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <title>The Complete Guide to Home Composting for Beginners</title>
  <meta name="description" content="Learn how to start composting at home with our beginner-friendly guide covering bins, materials, ratios, and troubleshooting common problems in detail.">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="canonical" href="https://example.com/composting">
  <meta property="og:title" content="Home Composting Guide">
  <script type="application/ld+json">{"@type":"Article"}</script>
</head>
<body>
  <h1>Home Composting for Beginners</h1>
  <h2>Choosing a Bin</h2>
  <p>%s</p>
  <h2>What to Compost</h2>
  <p>Coffee grounds, vegetable scraps, and dry leaves all work well.</p>
  <img src="bin.jpg" alt="A compost bin">
  <a href="https://example.com/soil">Internal link</a>
  <a href="https://other.com/x">External link</a>
</body>
</html>
""" % (" ".join(["compost"] * 350))


BAD_PAGE = """
<html>
<head></head>
<body>
  <img src="a.jpg">
  <img src="b.jpg">
  <img src="c.jpg">
  <p>Too short.</p>
</body>
</html>
"""


def test_good_page_extracts_signals():
    a = audit_html(GOOD_PAGE, url="https://example.com/composting")
    assert a.title and TITLE_MIN <= len(a.title) <= TITLE_MAX
    assert a.meta_description and len(a.meta_description) <= META_MAX + 5
    assert a.h1 == ["Home Composting for Beginners"]
    assert "Choosing a Bin" in a.h2
    assert a.has_viewport is True
    assert a.canonical == "https://example.com/composting"
    assert a.lang == "en"
    assert a.open_graph is True
    assert a.structured_data is True
    assert a.word_count > 300
    assert a.images_total == 1
    assert a.images_missing_alt == 0
    assert a.links_internal >= 1
    assert a.links_external >= 1


def test_good_page_scores_high():
    a = audit_html(GOOD_PAGE, url="https://example.com/composting")
    assert a.score >= 90, [i.as_dict() for i in a.issues]


def test_bad_page_flags_critical_issues():
    a = audit_html(BAD_PAGE, url="https://example.com/bad")
    codes = {i.code for i in a.issues}
    assert "title.missing" in codes
    assert "h1.missing" in codes
    assert "content.thin" in codes
    assert "img.alt" in codes
    assert a.images_missing_alt == 3
    assert a.score < 60


def test_empty_html_does_not_crash():
    a = audit_html("", url="https://example.com/empty")
    assert a.score == 0 or a.score < 50
    assert a.word_count == 0


def test_noindex_is_critical():
    html = ('<html lang="en"><head><title>x-title-that-is-long-enough-here</title>'
            '<meta name="robots" content="noindex,follow"></head>'
            '<body><h1>Hi</h1></body></html>')
    a = audit_html(html)
    assert any(i.code == "robots.noindex" and i.severity == "critical"
               for i in a.issues)


def test_multiple_h1_warns():
    html = ("<html><head><title>title-goes-here-and-is-long-enough</title></head>"
            "<body><h1>One</h1><h1>Two</h1></body></html>")
    a = audit_html(html)
    assert any(i.code == "h1.multiple" for i in a.issues)


def test_as_dict_roundtrips():
    a = audit_html(GOOD_PAGE, url="https://example.com/x")
    d = a.as_dict()
    assert d["url"] == "https://example.com/x"
    assert isinstance(d["issues"], list)
    assert "score" in d
