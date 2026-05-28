import streamlit as st
import asyncpg
import asyncio
import os
import subprocess
import sys
import html as _html
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from datetime import datetime, date
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

# Windows CP1252 fix
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT")) if os.getenv("DB_PORT") else 5432,
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}


def clean(val):
    if val is None:
        return ""
    text = BeautifulSoup(str(val), "html.parser").get_text(separator=" ")
    return _html.escape(text.strip())


st.set_page_config(
    page_title="AARP Health Intelligence",
    page_icon=":hospital:",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@300;400;500;600;700&display=swap');

    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .main { background-color: #0a0a0f; color: #f0f0f0; }
    .stApp { background-color: #0a0a0f; }

    h1, h2, h3 {
        font-family: 'Bebas Neue', sans-serif;
        letter-spacing: 2px;
        color: #ffffff !important;
    }

    .dashboard-title {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 4rem;
        letter-spacing: 6px;
        background: linear-gradient(135deg, #ff6b35, #f7931e, #ffcd3c);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        line-height: 1;
        margin-bottom: 0;
    }

    .subtitle {
        font-family: 'DM Sans', sans-serif;
        font-size: 1rem;
        color: #888;
        letter-spacing: 4px;
        text-transform: uppercase;
        margin-top: 0;
    }

    .section-label {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 1.8rem;
        letter-spacing: 3px;
        color: #ff6b35;
        border-bottom: 2px solid #ff6b35;
        padding-bottom: 6px;
        margin-bottom: 16px;
    }

    .section-2-label {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 1.8rem;
        letter-spacing: 3px;
        color: #ffcd3c;
        border-bottom: 2px solid #ffcd3c;
        padding-bottom: 6px;
        margin-bottom: 16px;
    }

    .section-membership-label {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 1.8rem;
        letter-spacing: 3px;
        color: #a78bfa;
        border-bottom: 2px solid #a78bfa;
        padding-bottom: 6px;
        margin-bottom: 16px;
    }

    .membership-info-banner {
        background: rgba(167, 139, 250, 0.08);
        border: 1px solid rgba(167, 139, 250, 0.25);
        border-radius: 10px;
        padding: 12px 18px;
        font-size: 0.82rem;
        color: #a78bfa;
        letter-spacing: 1px;
        text-transform: uppercase;
        margin-bottom: 24px;
    }

    .article-card-container {
        background: #13131a;
        border: 1px solid #1e1e2e;
        border-radius: 12px;
        padding: 20px 22px;
        margin-bottom: 20px;
        transition: transform 0.25s ease, box-shadow 0.25s ease;
    }

    .article-card-container:hover {
        transform: translateY(-4px);
        box-shadow: 0 12px 40px rgba(255, 107, 53, 0.25);
    }

    .article-card-title-text a {
        font-size: 1.15rem;
        font-weight: 700;
        color: #ffffff;
        text-decoration: none;
        line-height: 1.45;
        transition: color 0.2s;
    }

    .article-card-title-text a:hover { color: #ff6b35; }

    .article-card-meta {
        font-size: 0.82rem;
        font-weight: 700;
        color: #ffffff;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        padding: 3px 10px;
        background: rgba(255, 107, 53, 0.15);
        border: 1px solid rgba(255, 107, 53, 0.35);
        border-radius: 4px;
        display: inline-block;
    }

    .article-card-link-btn {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        background: #1e1e2e;
        color: #ff6b35;
        border: 1px solid #ff6b35;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 6px 14px;
        border-radius: 20px;
        letter-spacing: 1px;
        text-transform: uppercase;
        text-decoration: none;
        white-space: nowrap;
        transition: background 0.2s, color 0.2s;
    }

    .article-card-link-btn:hover { background: #ff6b35; color: #000; }

    .freq-pill {
        display: inline-block;
        background: #2a1a00;
        color: #ffcd3c;
        border: 1px solid #ffcd3c;
        font-size: 0.72rem;
        font-weight: 700;
        padding: 2px 9px;
        border-radius: 20px;
        margin-left: 8px;
        letter-spacing: 1px;
    }

    .theme-block { margin-top: 18px; margin-bottom: 18px; }

    .theme-block-label {
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 2.5px;
        text-transform: uppercase;
        color: #888;
        margin-bottom: 10px;
    }

    .core-premise {
        font-size: 1.15rem;
        font-weight: 700;
        color: #ffffff;
        line-height: 1.6;
        padding: 14px 18px;
        background: linear-gradient(135deg, rgba(255,107,53,0.14), rgba(255,205,60,0.09));
        border-left: 3px solid #ff6b35;
        border-radius: 0 8px 8px 0;
    }

    .summary-text {
        font-size: 1rem;
        color: #e8e8e8;
        line-height: 1.8;
    }

    .sub-theme-item {
        display: flex;
        align-items: flex-start;
        gap: 10px;
        margin-bottom: 12px;
    }

    .sub-theme-bullet { color: #ff6b35; font-size: 1.2rem; line-height: 1.5; flex-shrink: 0; }
    .sub-theme-text { font-size: 1rem; color: #e0e0e0; line-height: 1.6; }

    .topic-tag {
        display: inline-block;
        background: #1a1a28;
        color: #ffcd3c;
        border: 1px solid rgba(255,205,60,0.45);
        font-size: 0.82rem;
        font-weight: 700;
        padding: 5px 14px;
        border-radius: 20px;
        margin: 4px 4px 4px 0;
        letter-spacing: 0.5px;
        text-transform: uppercase;
        transition: background 0.2s, border-color 0.2s;
    }

    .topic-tag:hover { background: #ffcd3c; color: #000; border-color: #ffcd3c; }

    .sentiment-badge {
        display: inline-block;
        font-size: 0.72rem;
        font-weight: 700;
        padding: 3px 11px;
        border-radius: 20px;
        letter-spacing: 1px;
        text-transform: uppercase;
    }

    .sentiment-informative { background: #0d2238; color: #4db8ff; border: 1px solid #1a3a5c; }
    .sentiment-warning     { background: #240d0d; color: #ff6b6b; border: 1px solid #3a1a1a; }
    .sentiment-positive    { background: #0d240d; color: #6bff6b; border: 1px solid #1a3a1a; }
    .sentiment-negative    { background: #241a0d; color: #ffaa6b; border: 1px solid #3a2a1a; }

    .date-group-header {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 1.2rem;
        letter-spacing: 3px;
        color: #ffcd3c;
        margin: 28px 0 14px 0;
        border-left: 3px solid #ffcd3c;
        padding-left: 10px;
    }

    .metric-box {
        background: #13131a;
        border: 1px solid #1e1e2e;
        border-radius: 12px;
        padding: 22px;
        text-align: center;
        transition: transform 0.2s, box-shadow 0.2s;
    }

    .metric-box:hover {
        transform: translateY(-3px);
        box-shadow: 0 8px 24px rgba(255,107,53,0.15);
    }

    .metric-value {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 3rem;
        color: #ff6b35;
        line-height: 1;
    }

    .metric-label {
        font-size: 0.72rem;
        color: #666;
        letter-spacing: 2px;
        text-transform: uppercase;
        margin-top: 6px;
    }

    .stButton > button {
        background: linear-gradient(135deg, #ff6b35, #f7931e) !important;
        color: #000 !important;
        font-family: 'Bebas Neue', sans-serif !important;
        font-size: 1.1rem !important;
        letter-spacing: 2px !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 12px 32px !important;
        width: 100% !important;
        transition: all 0.2s ease !important;
    }

    .stButton > button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 20px rgba(255,107,53,0.4) !important;
    }

    .stTabs [data-baseweb="tab"] {
        font-family: 'Bebas Neue', sans-serif !important;
        font-size: 1.1rem !important;
        letter-spacing: 2px !important;
        color: #888 !important;
    }

    .stTabs [aria-selected="true"] { color: #ff6b35 !important; }

    .stSelectbox label, .stTextInput label, .stDateInput label {
        color: #888 !important;
        font-size: 0.8rem !important;
        letter-spacing: 2px !important;
        text-transform: uppercase !important;
    }

    div[data-testid="stSidebarContent"] {
        background: #0d0d14;
        border-right: 1px solid #1e1e2e;
    }

    .panel-divider {
        border: none;
        border-top: 2px solid #1e1e2e;
        margin: 48px 0 36px 0;
    }

    .stExpander {
        border: 1px solid #1e1e2e !important;
        border-radius: 10px !important;
        margin-bottom: 12px !important;
        background: #13131a !important;
        transition: box-shadow 0.3s ease, border-color 0.3s ease !important;
    }

    .stExpander:hover {
        box-shadow: 0 0 22px rgba(255, 107, 53, 0.4) !important;
        border-color: #ff6b35 !important;
    }

    .stExpander summary {
        font-size: 1rem !important;
        font-weight: 700 !important;
        color: #ffffff !important;
        padding: 14px 18px !important;
        letter-spacing: 0.5px !important;
    }

    .stExpander summary:hover { color: #ff6b35 !important; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# async helper
# ---------------------------------------------------------------------------

def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


async def fetch_data(query, *args):
    conn = await asyncpg.connect(**DB_CONFIG)
    rows = await conn.fetch(query, *args)
    await conn.close()
    return rows

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

FIXED_SECTIONS = [
    "conditions_and_treatments",
    "legal_articles",
    "trending_health_articles",
    "recalls_articles",
    "memberships_and_events",
]

DYNAMIC_SECTIONS = [
    "you_may_also_like_articles",
    "recommended_articles",
]

SECTION_LABELS = {
    "conditions_and_treatments":  "Conditions & Treatments",
    "recommended_articles":       "Recommended Articles",
    "legal_articles":             "AARP Fighting for You",
    "trending_health_articles":   "Trending Health",
    "recalls_articles":           "Recalls",
    "you_may_also_like_articles": "You May Also Like",
    "memberships_and_events":     "Memberships & Events",
}

BASE_URL = "https://www.aarp.org"

EVENT_KEYWORDS = [
    "event", "class", "activity", "workshop",
    "webinar", "seminar", "conference", "meet",
]


# ---------------------------------------------------------------------------
# url helper
# ---------------------------------------------------------------------------

def make_full_url(link):
    if not link or link == "N/A":
        return None
    if link.startswith("http"):
        return link
    return BASE_URL + link


# ---------------------------------------------------------------------------
# split helper — shared by both sub-tabs in Tab 4
# ---------------------------------------------------------------------------

def split_events_memberships(df):
    mask = (
        df["event_date"].notna() |
        df["event_summary"].notna() |
        df["event_location"].notna()
    )
    return df[mask].reset_index(drop=True), df[~mask].reset_index(drop=True)


# ---------------------------------------------------------------------------
# DB queries
# ---------------------------------------------------------------------------

def get_stats():
    rows = run_async(fetch_data("""
        SELECT
            (SELECT COUNT(DISTINCT link) FROM articles)    AS total_articles,
            (SELECT COUNT(*) FROM article_themes)          AS analyzed,
            (SELECT COUNT(DISTINCT section) FROM articles) AS sections,
            (SELECT MAX(last_seen) FROM articles)          AS last_run
    """))
    return dict(rows[0])


def get_available_dates():
    rows = run_async(fetch_data("""
        SELECT DISTINCT DATE(first_seen) AS scrape_date
        FROM articles WHERE first_seen IS NOT NULL
        ORDER BY scrape_date DESC
    """))
    return [r["scrape_date"] for r in rows]


def get_fixed_section_articles(section, date_from=None, date_to=None):
    args = [section]
    date_clause = ""
    if date_from and date_to:
        date_clause = "AND DATE(a.first_seen) >= $2 AND DATE(a.first_seen) <= $3"
        args += [date_from, date_to]
    rows = run_async(fetch_data(f"""
        SELECT
            a.title, a.category, a.appearance_count, a.first_seen, a.link,
            t.proposed_theme, t.summary, t.key_topics, t.sentiment,
            t.core_premise, t.sub_themes
        FROM articles a
        LEFT JOIN article_themes t ON a.link = t.link
        WHERE a.section = $1 {date_clause}
        ORDER BY a.appearance_count DESC
    """, *args))
    return pd.DataFrame([dict(r) for r in rows])


def get_membership_articles(date_from=None, date_to=None):
    """Date-filtered membership articles (used by the By Date sub-tab)."""
    args = ["memberships_and_events"]
    date_clause = ""
    if date_from and date_to:
        date_clause = "AND DATE(a.first_seen) >= $2 AND DATE(a.first_seen) <= $3"
        args += [date_from, date_to]
    rows = run_async(fetch_data(f"""
        SELECT
            a.title, a.category, a.appearance_count, a.first_seen, a.link,
            t.proposed_theme, t.summary, t.key_topics, t.sentiment,
            t.core_premise, t.sub_themes
        FROM articles a
        LEFT JOIN article_themes t ON a.link = t.link
        WHERE a.section = $1 {date_clause}
        ORDER BY a.first_seen DESC
    """, *args))
    return pd.DataFrame([dict(r) for r in rows])


def get_all_membership_articles():
    rows = run_async(fetch_data("""
        SELECT DISTINCT ON (a.link)
            a.title, a.category, a.appearance_count, a.first_seen, a.link,
            t.proposed_theme, t.summary, t.key_topics, t.sentiment,
            t.core_premise, t.sub_themes,
            ae.date             AS event_date,
            ae.time             AS event_time,
            ae.location         AS event_location,
            ae.full_description AS event_full_description,
            ae.summary          AS event_summary
        FROM articles a
        LEFT JOIN article_themes t  ON a.link = t.link
        LEFT JOIN article_events ae ON a.link = ae.link
        WHERE a.section = 'memberships_and_events'
        ORDER BY a.link, a.appearance_count DESC
    """))
    return pd.DataFrame([dict(r) for r in rows])

def get_dynamic_articles_by_date(date_from=None, date_to=None):
    section_placeholders = ", ".join([f"${i+1}" for i in range(len(DYNAMIC_SECTIONS))])
    args = list(DYNAMIC_SECTIONS)
    date_clause = ""
    if date_from and date_to:
        date_clause = f"AND DATE(a.first_seen) >= ${len(args)+1} AND DATE(a.first_seen) <= ${len(args)+2}"
        args += [date_from, date_to]
    rows = run_async(fetch_data(f"""
        SELECT
            DATE(a.first_seen) AS scrape_date,
            a.title, a.section, a.category,
            a.appearance_count, a.first_seen, a.link,
            t.proposed_theme, t.summary, t.key_topics, t.sentiment,
            t.core_premise, t.sub_themes
        FROM articles a
        LEFT JOIN article_themes t ON a.link = t.link
        WHERE a.section IN ({section_placeholders}) {date_clause}
        ORDER BY scrape_date DESC, a.appearance_count DESC
    """, *args))
    return pd.DataFrame([dict(r) for r in rows])


def get_sentiment_by_category():
    rows = run_async(fetch_data("""
        SELECT a.section, t.sentiment, COUNT(*) AS count
        FROM article_themes t
        JOIN articles a ON a.link = t.link
        GROUP BY a.section, t.sentiment
        ORDER BY a.section, count DESC
    """))
    return pd.DataFrame([dict(r) for r in rows])


def get_topic_clusters():
    rows = run_async(fetch_data("""
        SELECT topic_label, topic_summary, article_links, article_titles, article_count
        FROM article_topics
        ORDER BY article_count DESC
    """))
    return pd.DataFrame([dict(r) for r in rows])


# ---------------------------------------------------------------------------
# chart layout helper
# ---------------------------------------------------------------------------

def animated_chart_layout(fig, height=420):
    fig.update_layout(
        paper_bgcolor="#0a0a0f",
        plot_bgcolor="#0a0a0f",
        font=dict(color="#ffffff", family="DM Sans"),
        margin=dict(l=10, r=20, t=30, b=60),
        height=height,
        xaxis=dict(tickfont=dict(color="#aaa"), gridcolor="#1a1a2e", showgrid=True),
        yaxis=dict(tickfont=dict(color="#aaa"), gridcolor="#1a1a2e", showgrid=True),
        legend=dict(font=dict(color="#ccc"), bgcolor="rgba(0,0,0,0)"),
        coloraxis_showscale=False,
        transition={"duration": 800, "easing": "cubic-in-out"},
    )
    fig.update_traces(marker=dict(line=dict(width=0)))
    return fig


# ---------------------------------------------------------------------------
# article card renderer
# ---------------------------------------------------------------------------

def render_article_card(row, accent="#ff6b35"):
    link = make_full_url(row.get("link"))
    title_text = clean(row.get("title") or "")
    appearances = row.get("appearance_count", 1)
    category = clean(row.get("category") or "")
    sentiment = clean(row.get("sentiment") or "informative")

    sentiment_icons = {
        "informative": "🔵",
        "warning":     "🔴",
        "positive":    "🟢",
        "negative":    "🟠",
    }
    sentiment_icon = sentiment_icons.get(sentiment, "⚪")

    freq_label = f"  —  x{appearances} seen" if appearances and appearances > 1 else ""
    expander_label = f"{title_text}{freq_label}"

    glow_color = accent
    st.markdown(f"""
        <style>
            div[data-testid="stExpander"]:has(summary:hover) {{
                box-shadow: 0 0 22px {glow_color}55 !important;
                border-color: {glow_color} !important;
            }}
        </style>
    """, unsafe_allow_html=True)

    with st.expander(expander_label):

        meta_col1, meta_col2, meta_col3 = st.columns([2, 2, 2])
        with meta_col1:
            if category and category != "N/A":
                st.markdown(f"""
                    <div style="background:#1a1a28;border:1px solid rgba(255,205,60,0.3);
                    border-radius:6px;padding:6px 12px;font-size:0.8rem;color:#ffcd3c;
                    font-weight:700;letter-spacing:1px;text-transform:uppercase;">
                    📁 {category}</div>
                """, unsafe_allow_html=True)
        with meta_col2:
            sentiment_colors = {
                "informative": ("#0d2238", "#4db8ff"),
                "warning":     ("#240d0d", "#ff6b6b"),
                "positive":    ("#0d240d", "#6bff6b"),
                "negative":    ("#241a0d", "#ffaa6b"),
            }
            bg, fg = sentiment_colors.get(sentiment, ("#1a1a28", "#aaa"))
            st.markdown(f"""
                <div style="background:{bg};border:1px solid {fg};border-radius:6px;
                padding:6px 12px;font-size:0.8rem;color:{fg};font-weight:700;
                letter-spacing:1px;text-transform:uppercase;">
                {sentiment_icon} {sentiment}</div>
            """, unsafe_allow_html=True)
        with meta_col3:
            if link:
                st.markdown(f"""
                    <div style="background:#1e1e2e;border:1px solid #ff6b35;border-radius:6px;
                    padding:6px 12px;text-align:center;">
                    <a href="{link}" target="_blank" style="color:#ff6b35;font-weight:700;
                    font-size:0.8rem;letter-spacing:1px;text-decoration:none;">
                    ↗ READ ARTICLE</a></div>
                """, unsafe_allow_html=True)

        has_theme = pd.notna(row.get("proposed_theme")) and row.get("proposed_theme")
        if has_theme:
            st.markdown("<br>", unsafe_allow_html=True)

            core_premise = clean(row.get("core_premise") or row.get("proposed_theme") or "")
            summary      = clean(row.get("summary") or "")
            sub_themes   = row.get("sub_themes") or []
            topics       = row.get("key_topics") or []

            if appearances and appearances > 1:
                t1, t2, t3, t4, t5 = st.tabs([
                    "⬡ Core Premise", "◈ Summary", "⬢ Sub-Themes", "◈ Key Topics", "📊 Appearances",
                ])
            else:
                t1, t2, t3, t4 = st.tabs([
                    "⬡ Core Premise", "◈ Summary", "⬢ Sub-Themes", "◈ Key Topics",
                ])
                t5 = None

            with t1:
                if core_premise:
                    st.markdown(f"""
                        <div style="font-size:0.97rem;color:#e0e0e0;line-height:1.8;
                        padding:8px 4px;margin-top:8px;">{core_premise}</div>
                    """, unsafe_allow_html=True)
                else:
                    st.caption("No core premise extracted.")

            with t2:
                if summary:
                    st.markdown(f"""
                        <div style="font-size:0.97rem;color:#e0e0e0;line-height:1.8;
                        padding:8px 4px;margin-top:8px;">{summary}</div>
                    """, unsafe_allow_html=True)
                else:
                    st.caption("No summary extracted.")

            with t3:
                if sub_themes:
                    for t in sub_themes:
                        st.markdown(f"""
                            <div style="display:flex;align-items:flex-start;gap:10px;
                            margin-bottom:10px;padding:10px 14px;background:#13131a;
                            border-left:2px solid {accent};border-radius:0 6px 6px 0;">
                            <span style="color:{accent};font-size:1.1rem;flex-shrink:0;">›</span>
                            <span style="color:#e0e0e0;font-size:0.95rem;line-height:1.6;">
                            {clean(t)}</span></div>
                        """, unsafe_allow_html=True)
                else:
                    st.caption("No sub-themes extracted.")

            with t4:
                if topics:
                    tags = "  ".join([
                        f'<span style="background:#1a1a28;color:#ffcd3c;border:1px solid '
                        f'rgba(255,205,60,0.45);font-size:0.82rem;font-weight:700;padding:5px 14px;'
                        f'border-radius:20px;letter-spacing:0.5px;text-transform:uppercase;'
                        f'display:inline-block;margin:3px;">{clean(t)}</span>'
                        for t in topics
                    ])
                    st.markdown(
                        f"<div style='line-height:2.2;margin-top:8px;'>{tags}</div>",
                        unsafe_allow_html=True
                    )
                else:
                    st.caption("No key topics extracted.")

            if t5 is not None:
                with t5:
                    st.markdown(f"""
                        <div style="text-align:center;padding:20px;">
                            <div style="font-family:'Bebas Neue',sans-serif;font-size:3.5rem;
                            color:{accent};line-height:1;">{appearances}</div>
                            <div style="font-size:0.75rem;color:#666;letter-spacing:2px;
                            text-transform:uppercase;margin-top:6px;">
                            Times Seen Across Scrapes</div>
                        </div>
                    """, unsafe_allow_html=True)
        else:
            st.caption("No theme analysis available — run the theme extractor.")

# ---------------------------------------------------------------------------
# header
# ---------------------------------------------------------------------------

st.markdown('<p class="dashboard-title">AARP HEALTH INTEL</p>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Article Intelligence & Theme Analysis Dashboard</p>', unsafe_allow_html=True)
st.markdown("<br>", unsafe_allow_html=True)

try:
    stats = get_stats()
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f'<div class="metric-box"><div class="metric-value">{stats["total_articles"]}</div><div class="metric-label">Total Articles</div></div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="metric-box"><div class="metric-value">{stats["analyzed"]}</div><div class="metric-label">Themes Extracted</div></div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="metric-box"><div class="metric-value">{stats["sections"]}</div><div class="metric-label">Sections Tracked</div></div>', unsafe_allow_html=True)
    with col4:
        last_run = stats["last_run"]
        last_run_str = last_run.strftime("%b %d, %I:%M %p") if last_run else "Never"
        st.markdown(f'<div class="metric-box"><div class="metric-value" style="font-size:1.6rem">{last_run_str}</div><div class="metric-label">Last Scrape</div></div>', unsafe_allow_html=True)
except Exception as e:
    st.error(f"Database connection error: {e}")
    st.stop()

st.markdown("<br>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown('<p class="section-label">MENU</p>', unsafe_allow_html=True)

    url_input = st.text_input(
        "AARP Page URL",
        value="https://www.aarp.org/health/",
        placeholder="https://www.aarp.org/health/"
    )

    if st.button("SCRAPE NEW ARTICLES"):
        status = st.empty()
        status.info("Scraping in progress...")
        try:
            result = subprocess.run(
                [sys.executable, "main.py"],
                input=url_input, capture_output=True, text=True, timeout=300
            )
            if result.returncode == 0:
                status.empty(); st.success("Scraping complete!"); st.rerun()
            else:
                status.empty(); st.error("Scraping failed — check your connection and try again.")
        except Exception as e:
            status.empty(); st.error(f"Error: {e}")

    st.markdown("<br>", unsafe_allow_html=True)

    if st.button("EXTRACT THEMES"):
        status = st.empty()
        status.info("Extracting themes...")
        try:
            result = subprocess.run(
                [sys.executable, "theme_extractor.py"],
                capture_output=True, text=True, timeout=300
            )
            if result.returncode == 0:
                status.empty(); st.success("Themes extracted!"); st.rerun()
            else:
                status.empty(); st.error("Theme extraction failed — check your Groq API key.")
        except Exception as e:
            status.empty(); st.error(f"Error: {e}")

    st.markdown("<br>", unsafe_allow_html=True)

    if st.button("MODEL TOPICS"):
        status = st.empty()
        status.info("Clustering topics with Groq...")
        try:
            result = subprocess.run(
                [sys.executable, "topic_modeler.py"],
                capture_output=True, text=True, timeout=600
            )
            if result.returncode == 0:
                status.empty(); st.success("Topic clusters saved!"); st.rerun()
            else:
                status.empty()
                st.error("Topic modeling failed.")
                if result.stderr:
                    st.code(result.stderr[-800:], language="text")
        except Exception as e:
            status.empty(); st.error(f"Error: {e}")


# ---------------------------------------------------------------------------
# tabs
# ---------------------------------------------------------------------------

tab1, tab2, tab3, tab4 = st.tabs([
    "   SNAPSHOT",
    "   TREND ANALYSIS",
    "   SEARCH ARTICLES",
    "   MEMBERSHIPS & EVENTS",
])


# ==============================================================================
# TAB 1: SNAPSHOT
# ==============================================================================

with tab1:
    available_dates = get_available_dates()

    # SECTION 1 — fixed sections
    s1_col_select, s1_col_filter = st.columns([2, 3])
    with s1_col_select:
        snapshot_fixed = [s for s in FIXED_SECTIONS if s != "memberships_and_events"]
        selected_section_label = st.selectbox("SELECT SECTION", [SECTION_LABELS[s] for s in snapshot_fixed])
        selected_section_key = next(k for k, v in SECTION_LABELS.items() if v == selected_section_label and k in snapshot_fixed)

    with s1_col_filter:
        s1_filter_mode = st.radio("Date Filter", ["Latest", "Single Date", "Date Range"], horizontal=True, key="s1_filter")

    st.markdown(f'<p class="section-label">{clean(selected_section_label).upper()}</p>', unsafe_allow_html=True)

    s1_date_from = s1_date_to = None
    if s1_filter_mode == "Single Date" and available_dates:
        s1_date = st.selectbox("SELECT DATE", available_dates, format_func=lambda d: d.strftime("%B %d, %Y"), key="s1_date")
        s1_date_from = s1_date_to = s1_date
    elif s1_filter_mode == "Date Range":
        c1, c2 = st.columns(2)
        with c1:
            s1_date_from = st.date_input("FROM", value=available_dates[-1] if available_dates else date.today(), key="s1_from")
        with c2:
            s1_date_to = st.date_input("TO", value=available_dates[0] if available_dates else date.today(), key="s1_to")

    st.markdown("<br>", unsafe_allow_html=True)

    try:
        s1_df = get_fixed_section_articles(selected_section_key, s1_date_from, s1_date_to)
        if s1_df.empty:
            st.info("No articles found for this section / date selection.")
        else:
            st.markdown(
                f'<p style="color:#444;font-size:0.72rem;letter-spacing:1px;'
                f'text-transform:uppercase;margin-bottom:16px">{len(s1_df)} articles</p>',
                unsafe_allow_html=True
            )
            for _, row in s1_df.iterrows():
                render_article_card(row, accent="#ff6b35")
    except Exception as e:
        st.error(f"Error loading section: {e}")

    # SECTION 2 — dynamic sections
    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    dynamic_label = " & ".join([SECTION_LABELS[s] for s in DYNAMIC_SECTIONS])
    st.markdown(f'<p class="section-2-label">{clean(dynamic_label).upper()}</p>', unsafe_allow_html=True)

    s2_filter_mode = st.radio("Date Filter", ["Latest", "Single Date", "Date Range"], horizontal=True, key="s2_filter")
    s2_date_from = s2_date_to = None

    if s2_filter_mode == "Latest":
        if available_dates:
            s2_date_from = s2_date_to = available_dates[0]
    elif s2_filter_mode == "Single Date" and available_dates:
        s2_date = st.selectbox("SELECT DATE", available_dates, format_func=lambda d: d.strftime("%B %d, %Y"), key="s2_date")
        s2_date_from = s2_date_to = s2_date
    elif s2_filter_mode == "Date Range":
        c1, c2 = st.columns(2)
        with c1:
            s2_date_from = st.date_input("FROM", value=available_dates[-1] if available_dates else date.today(), key="s2_from")
        with c2:
            s2_date_to = st.date_input("TO", value=available_dates[0] if available_dates else date.today(), key="s2_to")

    st.markdown("<br>", unsafe_allow_html=True)

    try:
        s2_df = get_dynamic_articles_by_date(s2_date_from, s2_date_to)
        if s2_df.empty:
            st.info("No dynamic articles found for this date selection.")
        else:
            grouped = s2_df.groupby("scrape_date", sort=False)
            for scrape_date, group in grouped:
                date_label = scrape_date.strftime("%B %d, %Y") if hasattr(scrape_date, "strftime") else str(scrape_date)
                for section_key in DYNAMIC_SECTIONS:
                    section_group = group[group["section"] == section_key]
                    if section_group.empty:
                        continue
                    section_name = clean(SECTION_LABELS.get(section_key, section_key))
                    st.markdown(
                        f'<div class="date-group-header">{clean(date_label)} &nbsp;&middot;&nbsp; {section_name} &nbsp;'
                        f'<span style="color:#444;font-size:0.85rem">({len(section_group)} articles)</span></div>',
                        unsafe_allow_html=True
                    )
                    for _, row in section_group.iterrows():
                        render_article_card(row, accent="#ffcd3c")
    except Exception as e:
        st.error(f"Error loading dynamic content: {e}")


# ==============================================================================
# TAB 2: TREND ANALYSIS
# ==============================================================================

with tab2:

    st.markdown('<p class="section-label">SENTIMENT BY CATEGORY</p>', unsafe_allow_html=True)
    st.markdown('<p style="color:#555;font-size:0.75rem;letter-spacing:1px;text-transform:uppercase;margin-bottom:20px">Which sections lean informative vs warning — based on all extracted themes</p>', unsafe_allow_html=True)

    try:
        sentiment_cat_df = get_sentiment_by_category()
        if sentiment_cat_df.empty:
            st.info("No theme data yet — run the theme extractor first.")
        else:
            sentiment_cat_df["section_label"] = sentiment_cat_df["section"].map(
                lambda s: SECTION_LABELS.get(s, s)
            )
            color_map = {
                "informative": "#4db8ff",
                "warning":     "#ff6b6b",
                "positive":    "#6bff6b",
                "negative":    "#ffaa6b",
            }
            fig_cat = px.bar(
                sentiment_cat_df,
                x="section_label", y="count",
                color="sentiment",
                barmode="group",
                color_discrete_map=color_map,
                labels={"section_label": "", "count": "Articles", "sentiment": "Sentiment"},
            )
            fig_cat = animated_chart_layout(fig_cat, height=460)
            fig_cat.update_traces(
                marker_line_width=0,
                hovertemplate="<b>%{x}</b><br>%{fullData.name}: %{y}<extra></extra>",
            )
            fig_cat.update_layout(
                bargap=0.25,
                bargroupgap=0.08,
                xaxis=dict(tickfont=dict(size=11, color="#ccc"), gridcolor="#1a1a2e"),
            )
            st.plotly_chart(fig_cat, width='stretch')

    except Exception as e:
        st.error(f"Error: {e}")

    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    st.markdown('<p class="section-label">TOPIC CLUSTERS & THEMATIC MAP</p>', unsafe_allow_html=True)
    st.markdown('<p style="color:#555;font-size:0.75rem;letter-spacing:1px;text-transform:uppercase;margin-bottom:20px">Explore high-level AI discovered clusters and their underlying scraped sources</p>', unsafe_allow_html=True)

    try:
        topic_df = get_topic_clusters()
        if topic_df.empty:
            st.info("No topic clusters modeled yet — run the Topic Modeler from the sidebar.")
        else:
            map_col, details_col = st.columns([3, 2])

            with map_col:
                fig_clusters = px.bar(
                    topic_df,
                    x="article_count",
                    y="topic_label",
                    orientation="h",
                    color="article_count",
                    color_continuous_scale=["#ffcd3c", "#f7931e", "#ff6b35"],
                    labels={"article_count": "Number of Articles", "topic_label": ""},
                )
                fig_clusters = animated_chart_layout(fig_clusters, height=450)
                fig_clusters.update_layout(
                    yaxis=dict(autorange="reversed", tickfont=dict(size=12, color="#fff")),
                    xaxis=dict(title=dict(text="Total Tracked Articles", font=dict(size=10, color="#888")))
                )
                fig_clusters.update_traces(
                    hovertemplate="<b>%{y}</b><br>Volume: %{x} articles<extra></extra>"
                )
                st.plotly_chart(fig_clusters, use_container_width=True)

            with details_col:
                selected_label = st.selectbox(
                    "INSPECT TOPIC CLUSTER",
                    options=topic_df["topic_label"].tolist()
                )
                cluster_row = topic_df[topic_df["topic_label"] == selected_label].iloc[0]

                st.markdown('<div class="theme-block-label">Cluster Narrative Summary</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="cluster-summary-box">{clean(cluster_row["topic_summary"])}</div>', unsafe_allow_html=True)

                st.markdown('<div class="theme-block-label">Associated Source Articles</div>', unsafe_allow_html=True)

                titles = cluster_row["article_titles"] or []
                links  = cluster_row["article_links"]  or []

                if isinstance(titles, str):
                    titles = [t.strip().strip('"') for t in titles.strip('{}').split(',')]
                if isinstance(links, str):
                    links = [l.strip().strip('"') for l in links.strip('{}').split(',')]

                if not titles:
                    st.caption("No linked source records found for this aggregate domain cluster.")
                else:
                    for t_idx, title in enumerate(titles):
                        clean_title = clean(title)
                        raw_link = links[t_idx] if t_idx < len(links) else None
                        full_url = make_full_url(raw_link)

                        st.markdown('<div class="cluster-article-row">', unsafe_allow_html=True)
                        row_c1, row_c2 = st.columns([5, 1])
                        with row_c1:
                            st.markdown(f'<div class="cluster-article-title">&bull; {clean_title}</div>', unsafe_allow_html=True)
                        with row_c2:
                            if full_url:
                                st.markdown(f'<div style="text-align:right;"><a href="{full_url}" target="_blank" class="cluster-article-link">LINK</a></div>', unsafe_allow_html=True)
                        st.markdown('</div>', unsafe_allow_html=True)

    except Exception as e:
        st.error(f"Error compiling structural trend mappings: {e}")

# ==============================================================================
# TAB 3: SEARCH ARTICLES
# ==============================================================================

with tab3:

    st.markdown('<p class="section-label">SEARCH ARTICLES</p>', unsafe_allow_html=True)
    st.markdown(
        '<p style="color:#555;font-size:0.75rem;letter-spacing:1px;text-transform:uppercase;'
        'margin-bottom:20px">Full-text search across all scraped articles and extracted themes</p>',
        unsafe_allow_html=True,
    )

    # ── search controls ──────────────────────────────────────────────────────
    search_col1, search_col2, search_col3 = st.columns([3, 2, 2])

    with search_col1:
        search_query = st.text_input(
            "SEARCH QUERY",
            placeholder="e.g. diabetes, Medicare, alzheimer's…",
            key="search_query",
        )

    with search_col2:
        all_section_labels = ["All Sections"] + [SECTION_LABELS[s] for s in FIXED_SECTIONS + DYNAMIC_SECTIONS]
        search_section_label = st.selectbox("FILTER BY SECTION", all_section_labels, key="search_section")
        search_section_key = None
        if search_section_label != "All Sections":
            search_section_key = next(
                (k for k, v in SECTION_LABELS.items() if v == search_section_label), None
            )

    with search_col3:
        search_sentiment = st.selectbox(
            "FILTER BY SENTIMENT",
            ["All", "informative", "positive", "warning", "negative"],
            key="search_sentiment",
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # ── search function ───────────────────────────────────────────────────────
    def search_articles(query, section=None, sentiment=None):
        conditions = []
        args = []
        idx = 1

        if query and query.strip():
            term = f"%{query.strip().lower()}%"
            conditions.append(
                f"(LOWER(a.title) LIKE ${idx} OR LOWER(t.summary) LIKE ${idx} "
                f"OR LOWER(t.core_premise) LIKE ${idx} "
                f"OR LOWER(t.proposed_theme) LIKE ${idx})"
            )
            args.append(term)
            idx += 1

        if section:
            conditions.append(f"a.section = ${idx}")
            args.append(section)
            idx += 1

        if sentiment and sentiment != "All":
            conditions.append(f"t.sentiment = ${idx}")
            args.append(sentiment)
            idx += 1

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        sql = f"""
            SELECT
                a.title, a.category, a.appearance_count, a.first_seen,
                a.link, a.section,
                t.proposed_theme, t.summary, t.key_topics, t.sentiment,
                t.core_premise, t.sub_themes
            FROM articles a
            LEFT JOIN article_themes t ON a.link = t.link
            {where}
            ORDER BY a.appearance_count DESC, a.first_seen DESC
            LIMIT 200
        """
        rows = run_async(fetch_data(sql, *args))
        return pd.DataFrame([dict(r) for r in rows])

    # ── run search ────────────────────────────────────────────────────────────
    if search_query.strip() or search_section_key or (search_sentiment and search_sentiment != "All"):
        try:
            results_df = search_articles(
                search_query,
                section=search_section_key,
                sentiment=search_sentiment if search_sentiment != "All" else None,
            )

            if results_df.empty:
                st.info("No articles matched your search — try different keywords or broaden your filters.")
            else:
                # result count + section breakdown pill row
                section_counts = results_df["section"].value_counts()
                pills_html = "  ".join([
                    f'<span style="background:#1a1a28;color:#ffcd3c;border:1px solid '
                    f'rgba(255,205,60,0.4);font-size:0.72rem;font-weight:700;padding:3px 11px;'
                    f'border-radius:20px;letter-spacing:0.5px;text-transform:uppercase;'
                    f'display:inline-block;margin:2px;">'
                    f'{clean(SECTION_LABELS.get(sec, sec))} &nbsp;<span style="color:#ff6b35">'
                    f'{cnt}</span></span>'
                    for sec, cnt in section_counts.items()
                ])
                st.markdown(
                    f'<p style="color:#444;font-size:0.72rem;letter-spacing:1px;'
                    f'text-transform:uppercase;margin-bottom:8px">{len(results_df)} results</p>'
                    f'<div style="margin-bottom:20px;line-height:2.2">{pills_html}</div>',
                    unsafe_allow_html=True,
                )

                # group by section for readability
                for section_key, group in results_df.groupby("section"):
                    section_name = clean(SECTION_LABELS.get(section_key, section_key))
                    st.markdown(
                        f'<div class="date-group-header">{section_name} '
                        f'<span style="color:#444;font-size:0.85rem">({len(group)} articles)</span></div>',
                        unsafe_allow_html=True,
                    )
                    for _, row in group.iterrows():
                        render_article_card(row, accent="#ff6b35")

        except Exception as e:
            st.error(f"Search error: {e}")
    else:
        # empty state
        st.markdown(
            '<div style="text-align:center;padding:60px 20px;">'
            '<div style="font-family:\'Bebas Neue\',sans-serif;font-size:4rem;'
            'color:#1e1e2e;letter-spacing:6px;">SEARCH</div>'
            '<div style="color:#444;font-size:0.85rem;letter-spacing:2px;'
            'text-transform:uppercase;margin-top:8px">'
            'Enter a keyword above to begin searching articles</div>'
            '</div>',
            unsafe_allow_html=True,
        )


# ==============================================================================
# TAB 4: MEMBERSHIPS & EVENTS
# ==============================================================================

with tab4:

    st.markdown('<p class="section-membership-label">MEMBERSHIPS & EVENTS</p>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    try:
        all_mem_df = get_all_membership_articles()

        if all_mem_df.empty:
            st.info("No membership & event articles found — run the scraper first.")
        else:
            events_df, memberships_df = split_events_memberships(all_mem_df)

            col_ev, col_mem = st.columns(2)

            # ── LEFT: EVENTS ─────────────────────────────────────────────────
            with col_ev:
                st.markdown(
                    f'<div style="font-family:\'Bebas Neue\',sans-serif;font-size:1.6rem;'
                    f'letter-spacing:4px;color:#a78bfa;border-bottom:2px solid #a78bfa;'
                    f'padding-bottom:6px;margin-bottom:20px;">'
                    f'EVENTS &nbsp;<span style="color:#444;font-size:1rem">({len(events_df)})</span></div>',
                    unsafe_allow_html=True,
                )

                if events_df.empty:
                    st.caption("No events detected.")
                else:
                    # Combined events summary block
                    event_titles = []
                    event_summaries = []
                    event_links = []

                    for _, row in events_df.iterrows():
                        title = clean(row.get("title") or "")
                        summary = clean(row.get("core_premise") or row.get("summary") or row.get("proposed_theme") or "")
                        link = make_full_url(row.get("link"))

                        if title:
                            event_titles.append(title)
                        if summary:
                            event_summaries.append(summary)
                        if link:
                            event_links.append((title, link))

                    # Render one combined block per event — title + summary stacked, no cards
                    for _, row in events_df.iterrows():
                        title    = clean(row.get("title") or "")
                        event_summary = row.get("event_summary")
                        summary  = clean(
                            event_summary if (event_summary and str(event_summary).strip() not in ("", "None", "nan"))
                            else (row.get("core_premise") or "")
                        )
                        link     = make_full_url(row.get("link"))
                        category = clean(row.get("category") or "Event")

                        date_parts = [
                            row.get("event_date") or "",
                            row.get("event_time") or "",
                            row.get("event_location") or "",
                        ]
                        date_line = " &nbsp;·&nbsp; ".join(
                            clean(p) for p in date_parts if p and p != "N/A"
                        )

                        st.markdown(f"""
                            <div style="background:#13131a;border:1px solid rgba(167,139,250,0.2);
                            border-left:3px solid #a78bfa;border-radius:0 10px 10px 0;
                            padding:16px 18px;margin-bottom:14px;">
                                <div style="font-size:0.72rem;font-weight:700;color:#a78bfa;
                                letter-spacing:2px;text-transform:uppercase;margin-bottom:6px;">
                                {category}</div>
                                <div style="font-size:1rem;font-weight:700;color:#ffffff;
                                line-height:1.45;margin-bottom:8px;">{title}</div>
                                {f'<div style="font-size:0.78rem;color:#888;letter-spacing:1px;margin-bottom:10px;">📅 {date_line}</div>' if date_line else ''}
                                {f'<div style="font-size:0.88rem;color:#c4b5fd;line-height:1.7;">{summary}</div>' if summary else ''}
                                {f'<a href="{link}" target="_blank" style="display:inline-block;margin-top:10px;font-size:0.72rem;font-weight:700;color:#a78bfa;border:1px solid #a78bfa;padding:4px 12px;border-radius:20px;text-decoration:none;letter-spacing:1px;text-transform:uppercase;">↗ VIEW</a>' if link else ''}
                            </div>
                        """, unsafe_allow_html=True)

            # ── RIGHT: MEMBERSHIPS ────────────────────────────────────────────
            with col_mem:
                st.markdown(
                    f'<div style="font-family:\'Bebas Neue\',sans-serif;font-size:1.6rem;'
                    f'letter-spacing:4px;color:#c4b5fd;border-bottom:2px solid #c4b5fd;'
                    f'padding-bottom:6px;margin-bottom:20px;">'
                    f'MEMBERSHIPS &nbsp;<span style="color:#444;font-size:1rem">({len(memberships_df)})</span></div>',
                    unsafe_allow_html=True,
                )

                if memberships_df.empty:
                    st.caption("No membership content detected.")
                else:
                    for _, row in memberships_df.iterrows():
                        title    = clean(row.get("title") or "")
                        summary  = clean(row.get("core_premise") or row.get("summary") or row.get("proposed_theme") or "")
                        link     = make_full_url(row.get("link"))
                        category = clean(row.get("category") or "")

                        st.markdown(f"""
                            <div style="background:#13131a;border:1px solid rgba(196,181,253,0.2);
                            border-left:3px solid #c4b5fd;border-radius:0 10px 10px 0;
                            padding:16px 18px;margin-bottom:14px;">
                                <div style="font-size:0.72rem;font-weight:700;color:#c4b5fd;
                                letter-spacing:2px;text-transform:uppercase;margin-bottom:6px;">
                                {category if category and category != 'N/A' else 'Membership'}</div>
                                <div style="font-size:1rem;font-weight:700;color:#ffffff;
                                line-height:1.45;margin-bottom:8px;">{title}</div>
                                {f'<div style="font-size:0.88rem;color:#d8b4fe;line-height:1.7;">{summary}</div>' if summary else ''}
                                {f'<a href="{link}" target="_blank" style="display:inline-block;margin-top:10px;font-size:0.72rem;font-weight:700;color:#c4b5fd;border:1px solid #c4b5fd;padding:4px 12px;border-radius:20px;text-decoration:none;letter-spacing:1px;text-transform:uppercase;">↗ VIEW</a>' if link else ''}
                            </div>
                        """, unsafe_allow_html=True)

    except Exception as e:
        st.error(f"Error loading memberships & events: {e}")