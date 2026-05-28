# AARP Health Intelligence Scraper

A Python pipeline that scrapes AARP health articles and events, extracts AI-powered themes using Groq, and displays everything in a Streamlit dashboard.

---

## Project Structure

```
├── main.py              # Scraper — fetches articles and events from an AARP page
├── theme_extractor.py   # Runs Groq LLM analysis on scraped article bodies
├── topic_modeler.py     # Clusters articles into thematic groups via Groq
├── dashboard.py         # Streamlit dashboard for browsing all data
├── browser.py           # Playwright browser helpers (scraping, scrolling, fetching)
├── extractors.py        # BeautifulSoup parsers for each article section type
├── utils.py             # Shared text cleaning and URL helpers
├── requirements.txt     # Python dependencies
├── .env                 # Environment variables (not committed)
└── .gitignore
```

---

## Setup

### 1. Clone the repo and create a virtual environment

```bash
git clone https://github.com/your-username/your-repo.git
cd your-repo
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=your_database
DB_USER=your_user
DB_PASSWORD=your_password

GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

### 4. Set up the PostgreSQL database

Make sure PostgreSQL is running and the database exists. Tables are created automatically on first run.

---

## Usage

### Scrape articles

```bash
python main.py
# Enter the AARP page URL when prompted, e.g. https://www.aarp.org/health/
```

### Extract themes with Groq

```bash
python theme_extractor.py
```

### Model topic clusters

```bash
python topic_modeler.py
```

### Launch the dashboard

```bash
streamlit run dashboard.py
```

All three pipeline steps are also available as buttons in the dashboard sidebar.

---

## What Gets Scraped

| Section | Description |
|---|---|
| Conditions & Treatments | Featured health condition articles |
| Recommended Articles | Personalised article cards |
| AARP Fighting for You | Legal/advocacy articles |
| Trending Health | Trending health articles |
| Recalls | Product recall articles |
| You May Also Like | Dynamic recommendation rail |
| Memberships & Events | Membership offers and AARP events |

Events get an additional detail-page scrape for date, time, location, and full description, then a 2–3 sentence Groq summary.

---

## Database Tables

| Table | Contents |
|---|---|
| `articles` | All scraped articles with section, body, and appearance tracking |
| `article_themes` | Groq-extracted summary, core premise, sub-themes, topics, sentiment |
| `article_events` | Event-specific fields: date, time, location, full description, summary |
| `article_topics` | Groq-clustered topic groups across all articles |
| `page_info` | Page heading and description, tracked for changes |

---

## Environment Variables

| Variable | Description |
|---|---|
| `DB_HOST` | PostgreSQL host |
| `DB_PORT` | PostgreSQL port (default 5432) |
| `DB_NAME` | Database name |
| `DB_USER` | Database user |
| `DB_PASSWORD` | Database password |
| `GROQ_API_KEY` | Your Groq API key |
| `GROQ_MODEL` | Groq model to use (default: `llama-3.3-70b-versatile`) |

---

## Requirements

- Python 3.10+
- PostgreSQL
- A [Groq API key](https://console.groq.com)
