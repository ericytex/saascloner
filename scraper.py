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
JS_EXTRACT = r"""
    (() => {
        const result = { 
            founded: null, 
            chart_data: null, 
            source: null,
            logo_url: null,
            all_time_revenue: null,
            rank: null,
            subscriptions: null,
            founder: null,
            location: null,
            business_details: null,
            tech_stack: null,
            asking_price: null,
            profit_margin: null
        };
        
        try {
            const nd = window.__NEXT_DATA__;
            if (nd && nd.props?.pageProps?.startup) {
                const s = nd.props.pageProps.startup;
                result.all_time_revenue = s.allTimeRevenue || null;
                result.rank = s.rank || null;
                result.subscriptions = s.activeSubscriptions || s.subscriptionsCount || null;
                result.founder = s.founder || null;
                result.location = s.countryName || s.countryCode || null;
                result.business_details = s.businessDetails || null;
                result.tech_stack = s.techStack || null;
                result.profit_margin = s.profitMargin || null;
                result.founded = String(s.founded || s.foundedYear || '');
                result.logo_url = s.logoUrl || s.iconUrl || null;
                result.asking_price = s.askingPrice || null;
                result.revenue_multiple = s.revenueMultiple || null;
                result.users = s.activeUsers || s.usersCount || null;
                result.business_type = s.businessType || null;
                
                // Status mapping
                result.for_sale = s.isForSale || (s.listingStatus === 'FOR_SALE') || false;
                result.buyers = s.interestedBuyersCount || 0;
                result.offers = s.offersReceivedCount || 0;

                // Rich Insights
                result.insights = {
                    value_proposition: s.valueProposition || s.tagline || null,
                    problem_solved: s.problemSolved || s.briefDescription || null,
                    target_audience: s.targetAudience || null
                };

                // Pricing
                result.pricing = s.pricingPlans || s.plans || null;
                result.categories = s.categories?.map(c => typeof c === 'string' ? c : c.name) || [];
                
                // Meta
                result.verification = {
                    source: s.verificationSource || s.paymentProvider || null,
                    verified: s.isVerified || false,
                    updated: s.updatedAt || s.lastSyncedAt || null
                };

                if (nd.props.pageProps.revenueData && Array.isArray(nd.props.pageProps.revenueData)) {
                    result.chart_data = nd.props.pageProps.revenueData;
                    result.source = '__NEXT_DATA__';
                }
            }
        } catch(e) {}

        // Fallback for logos/charts via DOM
        if (!result.logo_url) {
            const logoEl = document.querySelector('img[alt*="logo"]') || document.querySelector('header img');
            if (logoEl) result.logo_url = logoEl.src;
        }

        if (!result.chart_data) {
            try {
                const svg = document.querySelector('.recharts-surface');
                if (svg) {
                    const yTicks = [...document.querySelectorAll('.recharts-yAxis .recharts-cartesian-axis-tick-value tspan')]
                        .map(el => el.textContent.trim())
                        .filter(t => t.startsWith('$') || t === '$0');
                    const xTicks = [...document.querySelectorAll('.recharts-xAxis .recharts-cartesian-axis-tick-value tspan')]
                        .map(el => el.textContent.trim());

                    if (yTicks.length > 1 && xTicks.length > 1) {
                        const svgH = svg.getAttribute('height') || 400;
                        const yPad = 5;
                        const yBottom = Number(svgH) - 35;

                        function parseDollar(s) {
                            s = s.replace('$','').replace(',','');
                            if (s.includes('k')) return parseFloat(s)*1000;
                            if (s.includes('m')) return parseFloat(s)*1000000;
                            return parseFloat(s) || 0;
                        }

                        const yVals = yTicks.map(parseDollar).filter(v => !isNaN(v));
                        const yMin = Math.min(...yVals);
                        const yMax = Math.max(...yVals);

                        const segment = document.querySelectorAll('.recharts-area-curve');
                        if (segment.length > 0) {
                            let curvePath = null;
                            for (const p of segment) {
                                if (!p.getAttribute('stroke-dasharray')) { curvePath = p; break; }
                            }
                            if (!curvePath) curvePath = segment[segment.length - 1];
                            
                            const d = curvePath.getAttribute('d') || '';
                            const coords = [];
                            const re = /([MCL])\s*([\d.]+),([\d.]+)/g;
                            let m;
                            while ((m = re.exec(d)) !== null) {
                                coords.push({ x: parseFloat(m[2]), y: parseFloat(m[3]) });
                            }

                            const chartAreaH = yBottom - yPad;
                            const points = coords.map((c, i) => ({
                                date: xTicks[i] || `Point ${i+1}`,
                                revenue: Math.round(yMin + ((yBottom - c.y) / chartAreaH) * (yMax - yMin))
                            }));

                            if (points.length > 0) {
                                result.chart_data = points;
                                result.source = 'svg_parse';
                            }
                        }
                    }
                }
            } catch(e) {}
        }
        
        let el = document.createElement('script');
        el.id = '__trustmrr_extracted';
        el.type = 'application/json';
        el.textContent = JSON.stringify(result);
        document.body.appendChild(el);
    })();
"""

async def crawl4ai_enrich(app):
    """Use Crawl4AI (real Chromium) to extract full startup metadata including logos."""
    try:
        from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
        
        browser_cfg = BrowserConfig(
            browser_type="chromium",
            headless=True,
            extra_args=["--disable-blink-features=AutomationControlled"]
        )
        run_cfg = CrawlerRunConfig(
            js_code=[JS_EXTRACT],
            wait_for="js:() => { return window.__NEXT_DATA__ !== undefined || document.querySelector('img') !== null; }",
            delay_before_return_html=2.0,
            cache_mode=CacheMode.BYPASS,
            page_timeout=30000
        )

        async with AsyncWebCrawler(config=browser_cfg) as crawler:
            result = await crawler.arun(url=app['url'], config=run_cfg)
            
            data = None
            if result and result.html:
                soup = BeautifulSoup(result.html, "html.parser")
                tag = soup.find(id="__trustmrr_extracted")
                if tag and tag.string:
                    try:
                        data = json.loads(tag.string)
                    except json.JSONDecodeError:
                        pass
                        
            if data:
                app['logo_url'] = data.get('logo_url') or app.get('logo_url')
                app['Founded'] = data.get('founded') or app.get('Founded')
                app['all_time_revenue'] = data.get('all_time_revenue')
                app['rank'] = data.get('rank')
                app['subscriptions'] = data.get('subscriptions')
                app['location'] = data.get('location')
                app['profit_margin'] = data.get('profit_margin')
                
                # v6 Deep Features
                app['for_sale'] = data.get('for_sale')
                app['asking_price_usd'] = data.get('asking_price')
                app['revenue_multiple'] = data.get('revenue_multiple')
                app['buyers'] = data.get('buyers')
                app['offers'] = data.get('offers')
                app['users'] = data.get('users')
                app['business_type'] = data.get('business_type')
                
                if data.get('insights'):
                    i = data['insights']
                    app['value_proposition'] = i.get('value_proposition')
                    app['problem_solved'] = i.get('problem_solved')
                    app['target_audience'] = i.get('target_audience')
                
                if data.get('pricing'):
                    app['pricing_json'] = json.dumps(data['pricing'])
                
                if data.get('categories'):
                    app['categories_json'] = json.dumps(data['categories'])
                
                if data.get('verification'):
                    v = data['verification']
                    app['verification_source'] = v.get('source')
                    app['data_verified'] = v.get('verified')
                    app['last_updated_date'] = v.get('updated')

                if data.get('founder'):
                    f = data['founder']
                    app['founder_name'] = f.get('fullName') or f.get('displayName')
                    app['founder_handle'] = f.get('twitterHandle') or f.get('handle')
                    app['founder_followers'] = f.get('twitterFollowerCount')
                
                if data.get('tech_stack'):
                    ts = data['tech_stack']
                    app['tech_stack_frontend'] = ", ".join([t['name'] for t in ts if t.get('type') == 'FRONTEND'])
                    app['tech_stack_backend'] = ", ".join([t['name'] for t in ts if t.get('type') == 'BACKEND'])
                    app['tech_stack_json'] = json.dumps(ts)
                
                if data.get('business_details'):
                    app['business_details_json'] = json.dumps(data['business_details'])

                if data.get('chart_data'):
                    app['revenue_history'] = data['chart_data']
                    app['chart_source'] = data.get('source', 'unknown')
                    logger.info(f"  ✓ Deep enriched {app.get('name')} (v6 Intelligence + Charts).")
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