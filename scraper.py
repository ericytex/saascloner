#!/usr/bin/env python3
"""
TrustMRR Web Scraper v6 - Hybrid Architecture (Logo + Deep Extraction)
Stage 1: cloudscraper → fast concurrent listing sweep (extracts basic logos)
Stage 2: Crawl4AI (real Chromium) → deep metadata + HD logos + chart data
"""

import os

# ── Dynamic Stealth Browser Armature ──────────────────────────────────────────
_cloak_path = os.path.join(os.getcwd(), '.cloakbrowser', 'chrome')
if os.path.exists(_cloak_path):
    os.environ['PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH'] = _cloak_path

import csv
import json
import re
import argparse
import logging
import sqlite3
import asyncio
import threading
from datetime import datetime
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed

import cloudscraper
from bs4 import BeautifulSoup

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ── Helpers ───────────────────────────────────────────────────────────────────
def normalize_mrr(mrr_str):
    """Convert '$1.5k', '$3.5M', '$3,589,531' → float"""
    if not mrr_str:
        return 0.0
    s = str(mrr_str).lower().replace('$', '').replace(',', '').strip()
    multiplier = 1
    for suffix, mult in [('b', 1_000_000_000), ('m', 1_000_000), ('k', 1_000)]:
        if suffix in s:
            multiplier = mult
            s = s.replace(suffix, '')
            break
    try:
        m = re.search(r'([\d\.]+)', s)
        return float(m.group(1)) * multiplier if m else 0.0
    except Exception:
        return 0.0


# ── Stage 2: Crawl4AI chart + metadata extractor ──────────────────────────────
async def crawl4ai_enrich(app):
    """Use fast cloudscraper to extract full startup metadata from Next.js JSON (No Headless Browser Required)"""
    try:
        def fetch_and_parse():
            import cloudscraper
            from bs4 import BeautifulSoup
            scraper = cloudscraper.create_scraper()
            r = scraper.get(app['url'], timeout=15)
            if r.status_code != 200:
                return None
            soup = BeautifulSoup(r.text, "html.parser")
            script = soup.find("script", id="__NEXT_DATA__")
            if not script or not script.string:
                return None
            import json
            return json.loads(script.string)

        nd = await asyncio.to_thread(fetch_and_parse)
        if not nd:
            return

        s = nd.get('props', {}).get('pageProps', {}).get('startup', {})
        
        # Core
        app['logo_url'] = s.get('logoUrl') or s.get('iconUrl') or app.get('logo_url')
        app['Founded'] = str(s.get('founded') or s.get('foundedYear') or app.get('Founded', ''))
        app['all_time_revenue'] = s.get('allTimeRevenue')
        app['rank'] = s.get('rank')
        app['subscriptions'] = s.get('activeSubscriptions') or s.get('subscriptionsCount')
        app['location'] = s.get('countryName') or s.get('countryCode')
        app['profit_margin'] = s.get('profitMargin')

        # Deep Features
        app['for_sale'] = s.get('isForSale') or (s.get('listingStatus') == 'FOR_SALE') or False
        app['asking_price_usd'] = s.get('askingPrice')
        app['revenue_multiple'] = s.get('revenueMultiple')
        app['buyers'] = s.get('interestedBuyersCount', 0)
        app['offers'] = s.get('offersReceivedCount', 0)
        app['users'] = s.get('activeUsers') or s.get('usersCount')
        app['business_type'] = s.get('businessType')

        # Insights
        app['value_proposition'] = s.get('valueProposition') or s.get('tagline')
        app['problem_solved'] = s.get('problemSolved') or s.get('briefDescription')
        app['target_audience'] = s.get('targetAudience')

        # JSON fields
        app['pricing_json'] = json.dumps(s.get('pricingPlans') or s.get('plans') or [])
        categories = s.get('categories') or []
        app['categories_json'] = json.dumps([c if isinstance(c, str) else c.get('name') for c in categories])

        app['verification_source'] = s.get('verificationSource') or s.get('paymentProvider')
        app['data_verified'] = s.get('isVerified', False)
        app['last_updated_date'] = s.get('updatedAt') or s.get('lastSyncedAt')

        # Founder
        f = s.get('founder') or {}
        app['founder_name'] = f.get('fullName') or f.get('displayName')
        app['founder_handle'] = f.get('twitterHandle') or f.get('handle')
        app['founder_followers'] = f.get('twitterFollowerCount')

        # Tech Stack
        ts = s.get('techStack') or []
        app['tech_stack_frontend'] = ", ".join([t.get('name') for t in ts if isinstance(t, dict) and t.get('type') == 'FRONTEND'])
        app['tech_stack_backend'] = ", ".join([t.get('name') for t in ts if isinstance(t, dict) and t.get('type') == 'BACKEND'])
        app['tech_stack_json'] = json.dumps(ts)

        app['business_details_json'] = json.dumps(s.get('businessDetails') or {})

        # Chart Data
        rd = nd.get('props', {}).get('pageProps', {}).get('revenueData')
        if isinstance(rd, list) and len(rd) > 0:
            app['revenue_history'] = rd
            app['chart_source'] = '__NEXT_DATA__'
            logger.info(f"  ✓ Deep enriched {app.get('name')} (Fast JSON Extraction + Charts).")
        else:
            logger.debug(f"  ✓ Deep enriched {app.get('name')} (Metadata only).")

    except Exception as e:
        logger.debug(f"Deep enrichment error for {app.get('url')}: {e}")


# ── Main Scraper Class ────────────────────────────────────────────────────────
class TrustMRRScraperV2:
    def __init__(self, search_query=None, match_all=False, min_mrr=None,
                 founded_year=None, max_pages=15, scrape_charts=True):
        self.base_url = "https://trustmrr.com"
        self.search_query = search_query
        self.match_all = match_all
        self.min_mrr = min_mrr
        self.founded_year = str(founded_year) if founded_year else None
        self.max_pages = max_pages
        self.scrape_charts = scrape_charts
        self.apps = []
        self._lock = threading.Lock()

        self.session = cloudscraper.create_scraper(browser={
            'browser': 'chrome', 'platform': 'windows', 'desktop': True
        })

    def fetch_page(self, url, params=None, timeout=15):
        try:
            r = self.session.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:
            logger.debug(f"Fetch error {url}: {e}")
            return None

    def extract_app_data(self, container, href):
        app = {}
        try:
            app['url'] = urljoin(self.base_url, href)
            texts = list(container.stripped_strings)
            if not texts: return None
            
            app['name'] = texts[0] if texts else "Unknown"
            text_block = " ".join(texts)
            
            # Extract Logo from list
            img = container.find('img')
            if img: app['logo_url'] = urljoin(self.base_url, img.get('src', ''))

            if len(texts) > 1:
                app['description'] = texts[1] if len(texts[1]) > 5 else (texts[2] if len(texts) > 2 else "")
            
            money = re.findall(r'\$[\d,]+(?:\.\d+)?(?:[kmbKMB]+)?', text_block)
            if money: app['mrr'] = money[0]
            
            gm = re.search(r'(\d+(?:\.\d+)?)\s*%', text_block)
            if gm: app['growth_rate'] = f"{gm.group(1)}%"
            
            return app if app.get('name') else None
        except Exception: return None

    def find_startups_in_soup(self, soup):
        links = soup.find_all('a', href=re.compile(r'^/startup/'))
        seen, found = set(), []
        for link in links:
            href = link.get('href')
            if href in seen: continue
            container = link
            while (container and len(list(container.stripped_strings)) < 3
                   and container.name not in ['body', 'html', 'main']):
                container = container.parent
            app = self.extract_app_data(container, href)
            if app:
                found.append(app)
                seen.add(href)
        return found

    def _scrape_page(self, page):
        url = self.base_url
        params = {'page': page} if page > 1 else None
        r = self.fetch_page(url, params=params)
        if not r: return False
        soup = BeautifulSoup(r.content, 'html.parser')
        apps = self.find_startups_in_soup(soup)
        if apps:
            with self._lock: self.apps.extend(apps)
            return True
        return False

    def scrape_all(self):
        logger.info(f"Stage 1: Sweeping listing pages...")
        with ThreadPoolExecutor(max_workers=5) as executor:
            executor.map(self._scrape_page, range(1, self.max_pages + 1))
        
        if self.min_mrr:
            self.apps = [a for a in self.apps if normalize_mrr(a.get('mrr')) >= self.min_mrr]
        
        logger.info(f"Found {len(self.apps)} startups. Stage 2: Logo & Deep Enrichment...")
        if self.scrape_charts and self.apps:
            async def run_stage2():
                tasks = [crawl4ai_enrich(app) for app in self.apps]
                await asyncio.gather(*tasks)
            asyncio.run(run_stage2())

    def save_to_sqlite(self, db_filename):
        if not self.apps: return False
        try:
            conn = sqlite3.connect(db_filename)
            cur = conn.cursor()
            cur.execute('''CREATE TABLE IF NOT EXISTS trustmrr_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scrape_date TEXT, name TEXT, url TEXT UNIQUE,
                description TEXT, mrr TEXT, growth_rate TEXT, founded TEXT,
                category TEXT, logo_url TEXT, all_time_revenue TEXT, rank TEXT, subscriptions TEXT,
                location TEXT, profit_margin TEXT, founder_name TEXT, founder_handle TEXT,
                founder_followers TEXT, tech_stack_frontend TEXT, tech_stack_backend TEXT,
                business_details_json TEXT, chart_source TEXT, revenue_history_json TEXT
            )''')
            
            for col in ['logo_url', 'all_time_revenue', 'rank', 'subscriptions', 'location', 
                        'profit_margin', 'founder_name', 'founder_handle', 'founder_followers', 
                        'tech_stack_frontend', 'tech_stack_backend', 'business_details_json']:
                try: cur.execute(f'ALTER TABLE trustmrr_history ADD COLUMN {col} TEXT')
                except: pass

            # List of all intelligence columns for v6
            INTEL_COLS = [
                'scrape_date', 'name', 'url', 'description', 'mrr', 'growth_rate', 'founded',
                'logo_url', 'all_time_revenue', 'rank', 'subscriptions', 'location', 
                'profit_margin', 'founder_name', 'founder_handle', 'founder_followers', 
                'tech_stack_frontend', 'tech_stack_backend', 'tech_stack_json', 'business_details_json',
                'for_sale', 'asking_price_usd', 'revenue_multiple', 'buyers', 'offers',
                'all_time_revenue_usd', 'mrr_usd', 'monthly_revenue_last_30_days_usd',
                'revenue_change_percent', 'active_subscriptions', 'users', 'business_type',
                'value_proposition', 'problem_solved', 'target_audience', 'pricing_json',
                'categories_json', 'verification_source', 'data_verified', 'last_updated_date',
                'chart_source', 'revenue_history_json'
            ]

            scrape_date = datetime.now().isoformat()

            for app in self.apps:
                url = app.get('url', '')
                existing = cur.execute('SELECT id, revenue_history_json, logo_url FROM trustmrr_history WHERE url = ?', (url,)).fetchone()
                
                # MRR normalization for numeric mrr_usd
                app['mrr_usd'] = normalize_mrr(app.get('mrr'))
                
                rh_new = app.get('revenue_history', [])
                if existing:
                    row_id = existing[0]
                    logo = app.get('logo_url') or existing[2]
                    try: old_rh = json.loads(existing[1] or '[]')
                    except: old_rh = []
                    seen, merged = set(), []
                    for pt in old_rh + rh_new:
                        key = (str(pt.get('date', '')), pt.get('revenue', 0))
                        if key not in seen:
                            seen.add(key) ; merged.append(pt)
                    
                    app['revenue_history_json'] = json.dumps(merged)
                    app['scrape_date'] = scrape_date
                    app['logo_url'] = logo
                    
                    # Construct dynamic UPDATE
                    update_fields = [c for c in INTEL_COLS if c != 'url']
                    set_clause = ", ".join([f"{c}=?" for c in update_fields])
                    vals = [app.get(c) for c in update_fields] + [row_id]
                    
                    cur.execute(f'UPDATE trustmrr_history SET {set_clause} WHERE id=?', vals)
                else:
                    app['scrape_date'] = scrape_date
                    app['revenue_history_json'] = json.dumps(rh_new)
                    
                    # Construct dynamic INSERT
                    placeholders = ", ".join(["?" for _ in INTEL_COLS])
                    col_names = ", ".join(INTEL_COLS)
                    vals = [app.get(c) for c in INTEL_COLS]
                    
                    cur.execute(f'INSERT INTO trustmrr_history ({col_names}) VALUES ({placeholders})', vals)
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"SQLite error: {e}")
            return False

    def save_to_json(self, filename):
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.apps, f, indent=2, ensure_ascii=False)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('-s', '--search', nargs='+')
    p.add_argument('--min-mrr', type=float)
    p.add_argument('--pages', type=int, default=10)
    args = p.parse_args()

    scraper = TrustMRRScraperV2(search_query=args.search, min_mrr=args.min_mrr, max_pages=args.pages)
    scraper.scrape_all()

    if scraper.apps:
        res_dir = 'results'
        os.makedirs(res_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        scraper.save_to_json(os.path.join(res_dir, f'trustmrr_logos_{ts}.json'))
        scraper.save_to_sqlite(os.path.join(res_dir, 'trustmrr_database.db'))
        logger.info(f"Done. Saved {len(scraper.apps)} startups with full imagery.")

if __name__ == "__main__":
    main()