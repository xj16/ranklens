"""Offline tests for content-brief drafting."""

from seo.audit import audit_html
from seo.briefs import draft_brief


def test_basic_brief_structure():
    brief = draft_brief("home composting",
                        related_keywords=["compost bin", "composting for beginners"])
    assert brief.target_keyword == "home composting"
    assert brief.title
    assert brief.meta_description
    assert len(brief.meta_description) <= 160
    assert len(brief.outline) >= 5
    assert brief.target_word_count >= 600
    assert brief.questions
    assert brief.generated_with == "heuristics"


def test_related_keywords_deduped_against_target():
    brief = draft_brief("seo audit",
                        related_keywords=["seo audit", "SEO AUDIT", "seo checklist"])
    assert "seo audit" not in [r.lower() for r in brief.related_keywords]
    assert "seo checklist" in brief.related_keywords


def test_word_count_scales_with_competitors():
    long_html = "<html><body><p>%s</p></body></html>" % (" ".join(["word"] * 2000))
    comp = audit_html(long_html, url="https://example.com/a")
    brief = draft_brief("topic", competitors=[comp])
    # target should exceed the default 1200 when competitors are long
    assert brief.target_word_count > 1200


def test_markdown_export_contains_sections():
    brief = draft_brief("keyword research",
                        related_keywords=["keyword tools", "search volume"])
    md = brief.to_markdown()
    assert "# Content Brief: keyword research" in md
    assert "## Suggested outline" in md
    assert "## Key terms to include" in md
    assert "RankLens" in md


def test_key_terms_mined_from_competitor_headings():
    html = ("<html><head><title>Ultimate Kettlebell Workout Plan</title></head>"
            "<body><h1>Kettlebell</h1><h2>Kettlebell Swings</h2>"
            "<h2>Turkish Getups</h2></body></html>")
    comp = audit_html(html)
    brief = draft_brief("kettlebell workout", competitors=[comp])
    assert any("kettlebell" in t for t in brief.key_terms)


def test_as_dict_has_expected_keys():
    brief = draft_brief("x")
    d = brief.as_dict()
    for key in ("target_keyword", "title", "outline", "target_word_count",
                "generated_with"):
        assert key in d


def test_markdown_reflects_competitor_word_count_not_default():
    long_html = "<html><body><p>%s</p></body></html>" % (" ".join(["w"] * 2000))
    comp = audit_html(long_html, url="https://example.com/a")
    brief = draft_brief("topic", competitors=[comp])
    md = brief.to_markdown()
    # the markdown surfaces the data-driven target, not the 1200 fallback
    assert f"~{brief.target_word_count} words" in md
    assert brief.target_word_count != 1200


def test_no_competitors_uses_default_target():
    brief = draft_brief("topic")
    assert brief.target_word_count == 1200
