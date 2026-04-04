"""
TrustMRR Intelligence Platform — FastAPI Backend
Wraps the scraper engine into a REST API for the Next.js dashboard.
"""
import asyncio
import json
import os
import sqlite3
import sys
import threading
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

# ── Path setup ────────────────────────────────────────────────────────────────
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project root
DB_PATH = os.path.join(ROOT, "results", "trustmrr_database.db")

sys.path.insert(0, ROOT)

app = FastAPI(title="TrustMRR Intelligence API", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup_db_init():
    conn = get_conn()
    ensure_schema(conn)
    conn.close()



# ── DB helpers ──────────────────────────────────────────────────────────────
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_schema(conn):
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS search_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        search_date TEXT,
        query TEXT,
        min_mrr REAL,
        founded_year TEXT,
        pages INTEGER,
        result_count INTEGER
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS trustmrr_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scrape_date TEXT, name TEXT, url TEXT UNIQUE,
        description TEXT, mrr TEXT, growth_rate TEXT, founded TEXT,
        category TEXT, logo_url TEXT, all_time_revenue TEXT, rank TEXT, subscriptions TEXT,
        location TEXT, profit_margin TEXT, founder_name TEXT, founder_handle TEXT,
        founder_followers TEXT, tech_stack_frontend TEXT, tech_stack_backend TEXT,
        business_details_json TEXT, chart_source TEXT, revenue_history_json TEXT
    )""")
    
    cols = [
        ("chart_source", "TEXT"), ("revenue_history_json", "TEXT"), ("category", "TEXT"),
        ("logo_url", "TEXT"), ("all_time_revenue", "TEXT"), ("rank", "TEXT"), ("subscriptions", "TEXT"),
        ("location", "TEXT"), ("profit_margin", "TEXT"), ("founder_name", "TEXT"),
        ("founder_handle", "TEXT"), ("founder_followers", "TEXT"), 
        ("tech_stack_frontend", "TEXT"), ("tech_stack_backend", "TEXT"),
        ("business_details_json", "TEXT"), ("tech_stack_json", "TEXT"),
        ("for_sale", "BOOLEAN"), ("asking_price_usd", "REAL"), ("revenue_multiple", "REAL"),
        ("buyers", "INTEGER"), ("offers", "INTEGER"),
        ("all_time_revenue_usd", "REAL"), ("mrr_usd", "REAL"), ("monthly_revenue_last_30_days_usd", "REAL"),
        ("revenue_change_percent", "REAL"), ("active_subscriptions", "INTEGER"), ("users", "INTEGER"),
        ("business_type", "TEXT"), ("value_proposition", "TEXT"), ("problem_solved", "TEXT"),
        ("target_audience", "TEXT"), ("pricing_json", "TEXT"), ("categories_json", "TEXT"),
        ("verification_source", "TEXT"), ("data_verified", "BOOLEAN"), ("last_updated_date", "TEXT")
    ]
    for col, dtype in cols:
        try:
            cur.execute(f"ALTER TABLE trustmrr_history ADD COLUMN {col} {dtype}")
        except sqlite3.OperationalError:
            pass
    cur.execute("CREATE INDEX IF NOT EXISTS idx_startup_url ON trustmrr_history(url)")
    conn.commit()


# ── Active scrape state ────────────────────────────────────────────────────
_scrape_state = {"running": False, "progress": [], "result": None}
_scrape_lock = threading.Lock()


def _run_scraper_thread(keyword, min_mrr, founded_year, pages):
    global _scrape_state
    try:
        from scraper import TrustMRRScraperV2

        def log(msg):
            with _scrape_lock:
                _scrape_state["progress"].append(msg)

        log("🔍 Initialising scraper engine...")
        scraper = TrustMRRScraperV2(
            search_query=[keyword] if keyword else None,
            min_mrr=float(min_mrr) if min_mrr else None,
            founded_year=str(founded_year) if founded_year else None,
            max_pages=int(pages),
            scrape_charts=True,
        )
        log("📡 Stage 1: Sweeping listing pages...")
        scraper.scrape_all()
        log(f"✅ Complete — {len(scraper.apps)} matches found")

        # Persist to DB
        scraper.save_to_sqlite(DB_PATH)

        # Save search history
        conn = get_conn()
        conn.execute(
            """INSERT INTO search_history (search_date, query, min_mrr, founded_year, pages, result_count)
               VALUES (?,?,?,?,?,?)""",
            (datetime.now().isoformat(), keyword or "", min_mrr or 0, founded_year or "", pages, len(scraper.apps))
        )
        conn.commit()
        conn.close()

        with _scrape_lock:
            _scrape_state["result"] = scraper.apps
    except Exception as e:
        with _scrape_lock:
            _scrape_state["progress"].append(f"❌ Error: {str(e)}")
    finally:
        with _scrape_lock:
            _scrape_state["running"] = False


# ── Routes ───────────────────────────────────────────────────────────────────

@app.post("/api/search")
async def trigger_search(
    keyword: Optional[str] = Query(None),
    min_mrr: Optional[float] = Query(None),
    founded_year: Optional[str] = Query(None),
    pages: int = Query(5),
):
    """Trigger a live scrape. Returns immediately; poll /api/search/status for progress."""
    global _scrape_state
    with _scrape_lock:
        if _scrape_state["running"]:
            return {"status": "busy", "message": "A scrape is already running"}
        _scrape_state = {"running": True, "progress": [], "result": None}

    thread = threading.Thread(
        target=_run_scraper_thread,
        args=(keyword, min_mrr, founded_year, pages),
        daemon=True
    )
    thread.start()
    return {"status": "started", "message": "Scrape triggered successfully"}


@app.post("/api/leaderboard/refresh")
async def refresh_leaderboard():
    """Trigger a deep leaderboard scrape using Crawl4AI."""
    try:
        from scrape_leaderboard import scrape_leaderboard, save_to_db
        data = await scrape_leaderboard()
        save_to_db(data)
        return {"status": "ok", "count": len(data)}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/startups/deep-search")
async def deep_search_startup(url: str = Query(...)):
    """Perform a deep scrape on a single startup URL using Crawl4AI."""
    try:
        from scraper import crawl4ai_enrich, TrustMRRScraperV2
        
        conn = get_conn()
        row = conn.execute("SELECT * FROM trustmrr_history WHERE url = ?", (url,)).fetchone()
        conn.close()
        
        if not row:
            return {"status": "error", "message": "Startup not found in database"}

        app_data = dict(row)
        
        # Prevent completely redone scrapes if we already have it? 
        # The frontend checks this, but we'll do the enrichment anyway since endpoint was called
        await crawl4ai_enrich(app_data)
        
        scraper = TrustMRRScraperV2()
        scraper.apps = [app_data]
        scraper.save_to_sqlite(DB_PATH)
        
        # Reload and return
        conn = get_conn()
        updated_row = conn.execute("SELECT id, name, url, description, mrr, growth_rate, founded, category, logo_url, all_time_revenue, rank, subscriptions, location, profit_margin, founder_name, founder_handle, founder_followers, tech_stack_frontend, tech_stack_backend, tech_stack_json, business_details_json, for_sale, asking_price_usd, revenue_multiple, buyers, offers, all_time_revenue_usd, mrr_usd, monthly_revenue_last_30_days_usd, revenue_change_percent, active_subscriptions, users, business_type, value_proposition, problem_solved, target_audience, pricing_json, categories_json, verification_source, data_verified, last_updated_date, chart_source, revenue_history_json, scrape_date FROM trustmrr_history WHERE url = ?", (url,)).fetchone()
        conn.close()
        
        d = dict(updated_row) if updated_row else app_data
        for field in ["revenue_history_json", "pricing_json", "categories_json", "tech_stack_json", "business_details_json"]:
            try:
                d[field.replace("_json", "")] = json.loads(d.get(field) or "[]")
            except Exception:
                d[field.replace("_json", "")] = []

        return {"status": "ok", "data": d}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/search/status")
async def scrape_status():
    """Poll this to get live progress and results when ready."""
    with _scrape_lock:
        return {
            "running": _scrape_state["running"],
            "progress": list(_scrape_state["progress"]),
            "done": not _scrape_state["running"] and _scrape_state["result"] is not None,
            "result_count": len(_scrape_state["result"]) if _scrape_state["result"] else 0
        }


@app.get("/api/startups")
def get_startups(
    min_mrr: float = 0,
    year: Optional[str] = None,
    keyword: Optional[str] = None,
    limit: int = 100,
):
    """Return stored startups from DB with optional filters."""
    conn = get_conn()
    q = """SELECT id, name, url, description, mrr, growth_rate, founded, category,
                  logo_url, all_time_revenue, rank, subscriptions, location, profit_margin, 
                  founder_name, founder_handle, founder_followers, 
                  tech_stack_frontend, tech_stack_backend, tech_stack_json, business_details_json,
                  for_sale, asking_price_usd, revenue_multiple, buyers, offers,
                  all_time_revenue_usd, mrr_usd, monthly_revenue_last_30_days_usd,
                  revenue_change_percent, active_subscriptions, users, business_type,
                  value_proposition, problem_solved, target_audience, pricing_json,
                  categories_json, verification_source, data_verified, last_updated_date,
                  chart_source, revenue_history_json, scrape_date
           FROM trustmrr_history
           WHERE COALESCE(mrr_usd, 0) >= ?"""
    params = [min_mrr]
    if year:
        q += " AND founded LIKE ?"
        params.append(f"%{year}%")
    if keyword:
        q += " AND (name LIKE ? OR description LIKE ? OR category LIKE ? OR value_proposition LIKE ? OR target_audience LIKE ?)"
        params += [f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"]
    
    q += " ORDER BY COALESCE(mrr_usd, 0) DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(q, params).fetchall()
    conn.close()

    result = []
    for r in rows:
        d = dict(r)
        # Parse JSON fields
        for field in ["revenue_history_json", "pricing_json", "categories_json", "tech_stack_json"]:
            try:
                d[field.replace("_json", "")] = json.loads(d.get(field) or "[]")
            except Exception:
                d[field.replace("_json", "")] = []
        result.append(d)
    return {"startups": result, "count": len(result)}


@app.get("/api/history")
def get_history(limit: int = 50):
    """Return past search queries."""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM search_history ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return {"history": [dict(r) for r in rows]}


@app.get("/api/trends")
def get_trends():
    """Return growth analytics — top categories, avg MRR by year, top performers."""
    conn = get_conn()

    # Group by founded year
    by_year = conn.execute("""
        SELECT founded,
               COUNT(*) as count,
               AVG(CAST(
                   REPLACE(
                       REPLACE(
                           REPLACE(LOWER(ifnull(mrr, '0')), '$', ''), 
                           ',', ''
                       ), 
                       'k', '000'
                   ) AS REAL
               )) as avg_mrr
        FROM trustmrr_history
        WHERE founded IS NOT NULL AND founded != ''
        GROUP BY founded
        ORDER BY founded DESC
    """).fetchall()

    # Top 10 by MRR
    top = conn.execute("""
        SELECT name, url, mrr, founded, description
        FROM trustmrr_history
        ORDER BY CAST(
           REPLACE(REPLACE(REPLACE(LOWER(ifnull(mrr, '0')), 'k', '000'), '$', ''), ',', '') AS REAL
        ) DESC
        LIMIT 10
    """).fetchall()

    # Category breakdown from description
    cats = conn.execute("""
        SELECT description as category, COUNT(*) as count
        FROM trustmrr_history
        GROUP BY description
        ORDER BY count DESC
        LIMIT 20
    """).fetchall()

    conn.close()
    return {
        "by_year": [dict(r) for r in by_year],
        "top_performers": [dict(r) for r in top],
        "categories": [dict(r) for r in cats],
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "db": DB_PATH}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
