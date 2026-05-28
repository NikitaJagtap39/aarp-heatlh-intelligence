#extractors.py
from utils import clean_text


MEMBERSHIP_KEYWORDS = [
    "join", "member", "members", "membership", "offer", "offers",
    "benefit", "benefits", "discount", "discounts", "enroll",
    "exclusive", "community", "aarp community", "save", "savings",
    "deal", "deals", "free for members", "card", "rewards",
    "eligible", "free for", "tax-aide", "volunteer",
    "insurance plan",
]


def _is_membership(article):
    """Return True if the article's title or description contains a membership keyword."""
    haystack = (
        (article.get("title") or "") + " " + (article.get("description") or "")
    ).lower()
    return any(kw in haystack for kw in MEMBERSHIP_KEYWORDS)


def extract_featured_tile(tile):
    category_tag = tile.select_one(".uxdia-c-featured-tile__category")
    title_tag = tile.select_one(".uxdia-c-featured-tile__title a")
    description_tag = tile.select_one(".uxdia-c-featured-tile__description")

    link = None

    if title_tag and title_tag.get("href"):
        link = title_tag.get("href")
    elif description_tag and description_tag.get("href"):
        link = description_tag.get("href")

    return {
        "category": clean_text(category_tag),
        "title": clean_text(title_tag),
        "description": clean_text(description_tag),
        "link": link or "N/A"
    }


def find_article_by_category(soup, target_category):
    tiles = soup.select(".uxdia-c-featured-tile-wrapper")

    for tile in tiles:
        article = extract_featured_tile(tile)

        if article["category"].lower() == target_category.lower():
            return article

    return None


def extract_recommended_article_cards(soup):
    articles = []

    cards = soup.select('div[data-cta-url][data-productid^="article-"]')

    for card in cards:
        title_tag = card.select_one(".js-rfytitle")
        description_tag = card.select_one(".js-cmp-rfysubtitle")

        article = {
            "category": card.get("data-prod-category", "N/A"),
            "title": clean_text(title_tag),
            "description": clean_text(description_tag),
            "link": card.get("data-cta-url") or "N/A"
        }

        if article["title"] != "N/A" and article["link"] != "N/A":
            articles.append(article)

    return articles


def extract_legal_article_cards(soup):
    articles = []

    cards = soup.select(".uxdia-c-featured-tile-wrapper")

    for card in cards:
        title_tag = card.select_one(
            'a.uxdia-c-featured-tile__title_link[data-formelementid="AARPFFY-HEALTH-ARTICLES"]'
        )
        description_tag = card.select_one(".uxdia-c-featured-tile__description")

        if not title_tag:
            continue

        article = {
            "category": "AARP Fighting for You",
            "title": clean_text(title_tag),
            "description": clean_text(description_tag),
            "link": title_tag.get("href") or "N/A"
        }

        if article["title"] != "N/A" and article["link"] != "N/A":
            articles.append(article)

    return articles


def extract_trending_health_articles(soup):
    articles = []

    cards = soup.select(".uxdia-c-featured-tile-wrapper")

    for card in cards:
        title_tag = card.select_one(
            'a.uxdia-c-featured-tile__title_link[data-formelementid="TRENDING-HEALTH-MIXED"]'
        )
        category_tag = card.select_one(".uxdia-c-featured-tile__category")
        description_tag = card.select_one(".uxdia-c-featured-tile__description")

        if not title_tag:
            continue

        article = {
            "category": clean_text(category_tag),
            "title": clean_text(title_tag),
            "description": clean_text(description_tag),
            "link": title_tag.get("href") or "N/A"
        }

        if article["title"] != "N/A" and article["link"] != "N/A":
            articles.append(article)

    return articles


def extract_recalls_articles(soup):
    articles = []

    skip_links = {"/recalls/"}

    cards = soup.select(".uxdia-c-featured-tile-wrapper")

    for card in cards:
        title_tag = card.select_one(
            'a.uxdia-c-featured-tile__title_link[data-formelementid="RECALLS-HEALTH-ARTICLES"]'
        )
        description_tag = card.select_one(".uxdia-c-featured-tile__description")

        if not title_tag:
            continue

        link = title_tag.get("href") or "N/A"

        if link in skip_links:
            continue

        article = {
            "category": "Recalls",
            "title": clean_text(title_tag),
            "description": clean_text(description_tag),
            "link": link
        }

        if article["title"] != "N/A" and article["link"] != "N/A":
            articles.append(article)

    return articles


def extract_you_may_also_like_articles(soup):
    """Returns ALL you-may-also-like articles, including membership ones."""
    articles = []

    cards = soup.select(".uxdia-c-featured-tile__content-wrapper")

    for card in cards:
        if card.find_parent("template"):
            continue

        title_tag = card.select_one(".js-mvc-offer-recommended-article-pack-title")
        category_tag = card.select_one(".js-mvc-offer-recommended-article-pack-category")
        description_tag = card.select_one(".js-mvc-offer-recommended-article-pack-description")

        if not title_tag:
            continue

        link = title_tag.get("href")

        if not link:
            description_link = card.select_one("a.js-mvc-recommended-article-link")
            if description_link:
                link = description_link.get("href")

        article = {
            "category": clean_text(category_tag),
            "title": clean_text(title_tag),
            "description": clean_text(description_tag),
            "link": link or "N/A"
        }

        if article["title"] != "N/A" and article["link"] != "N/A":
            articles.append(article)

    return articles


def extract_membership_articles(soup):
    """
    Returns only the you-may-also-like articles that match membership keywords.
    These are saved additionally under the memberships_and_events section
    while still remaining in you_may_also_like_articles.
    """
    all_articles = extract_you_may_also_like_articles(soup)
    return [a for a in all_articles if _is_membership(a)]


def extract_event_cards(soup):
    """
    Extract event cards from the main page dedicated event containers.
    These are identified by data-productid starting with 'event-'.
    No keyword matching needed — if it's in this container, it's an event.
    """
    events = []

    cards = soup.select('div[data-productid^="event-"][data-cta-url]')

    for card in cards:
        title_tag   = card.select_one(".js-rfytitle")
        desc_tag    = card.select_one(".js-cmp-rfysubtitle")
        date_tag    = card.select_one(".js-cmp-rfydate")
        cat_tag     = card.select_one(".js-cmp-rfyeyebrow")

        event = {
            "category":    clean_text(cat_tag) or card.get("data-prod-category", "N/A"),
            "title":       clean_text(title_tag),
            "description": clean_text(desc_tag),
            "date_range":  clean_text(date_tag),
            "link":        card.get("data-cta-url") or "N/A",
            "product_id":  card.get("data-productid", "N/A"),
        }

        if event["title"] != "N/A" and event["link"] != "N/A":
            events.append(event)

    return events