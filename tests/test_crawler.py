"""
Tests for zone extraction from HTML.
"""
import pytest
from workers.crawler import extract_zones


def test_extract_zones_with_semantic_tags():
    """Test zone extraction with semantic HTML5 tags."""
    html = """
    <html>
    <body>
        <header>
            <h1>Welcome</h1>
            <p>Welcome to our site</p>
        </header>
        <main>
            <h2>Main Content</h2>
            <p>This is the main content area</p>
        </main>
        <footer>
            <p>Copyright 2026</p>
        </footer>
    </body>
    </html>
    """

    zones = extract_zones(html)

    assert len(zones) >= 2  # At least header and main
    zone_names = [z['zone_name'] for z in zones]
    assert 'Welcome' in zone_names or 'header' in zone_names


def test_extract_zones_with_headings():
    """Test zone extraction based on heading hierarchy."""
    html = """
    <html>
    <body>
        <h1>Introduction</h1>
        <p>Some intro text</p>

        <h2>Features</h2>
        <p>Feature list here</p>

        <h2>Pricing</h2>
        <p>Pricing information</p>
    </body>
    </html>
    """

    zones = extract_zones(html)

    assert len(zones) >= 3
    zone_names = [z['zone_name'] for z in zones]
    assert 'Introduction' in zone_names or 'Features' in zone_names


def test_extract_zones_fallback_full_page():
    """Test fallback to full_page when no zones detected."""
    html = """
    <html>
    <body>
        <div>
            <p>Just some text without semantic structure</p>
        </div>
    </body>
    </html>
    """

    zones = extract_zones(html)

    assert len(zones) >= 1
    # Should have at least one zone (full_page fallback)
    assert any('full_page' in z['zone_name'] or z['text'] for z in zones)


def test_extract_zones_ignores_empty():
    """Test that empty zones are not included."""
    html = """
    <html>
    <body>
        <section>
            <h2>Valid Zone</h2>
            <p>Content here</p>
        </section>
        <section>
            <!-- Empty section -->
        </section>
    </body>
    </html>
    """

    zones = extract_zones(html)

    # Should only get zones with actual text
    for zone in zones:
        assert len(zone['text']) > 0


def test_extract_zones_nested_structure():
    """Test zone extraction with nested semantic elements."""
    html = """
    <html>
    <body>
        <article>
            <h1>Article Title</h1>
            <section>
                <h2>Section 1</h2>
                <p>Section content</p>
            </section>
        </article>
    </body>
    </html>
    """

    zones = extract_zones(html)

    assert len(zones) >= 1
    # Should extract zones from article and/or section
    zone_texts = [z['text'] for z in zones]
    assert any('Article Title' in text or 'Section 1' in text for text in zone_texts)


def test_extract_zones_preserves_text():
    """Test that zone text content is preserved correctly."""
    html = """
    <html>
    <body>
        <main>
            <h1>Test Zone</h1>
            <p>This is important content that should be preserved exactly.</p>
        </main>
    </body>
    </html>
    """

    zones = extract_zones(html)

    assert len(zones) >= 1
    # Check that text content is captured
    all_text = ' '.join([z['text'] for z in zones])
    assert 'important content' in all_text.lower()
