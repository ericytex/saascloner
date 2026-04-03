#!/usr/bin/env python3
"""
TrustMRR Leaderboard Scraper - Specialized Crawler
Uses Crawl4AI + CloakBrowser to scroll the homepage and extract the leaderboard.
Ensures JS execution and infinite scroll handling.
"""

import os
import sys
import json
import asyncio
import logging
import sqlite3
from datetime import datetime

# ── Dynamic Stealth Browser Armature ──────────────────────────────────────────
_cloak_path = os.path.join(os.getcwd(), '.cloakbrowser', 'chrome')
if os.path.exists(_cloak_path):
    os.environ['PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH'] = _cloak_path

try:
    from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode
except ImportError:
    print("❌ Crawl4AI not found. Please install it: pip install crawl4ai")
    sys.exit(1)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.getcwd(), "results", "trustmrr_database.db")

# ── Selectors & JS ────────────────────────────────────────────────────────────
LEADERBOARD_JS = """
(() => {
    // Scroll multiple times to trigger infinite load
    async function deepScroll(times) {
        for (let i = 0; i < times; i++) {
            window.scrollTo(0, document.body.scrollHeight);
            await new Promise(r => setTimeout(r, 1500));
        }
    }
    
    return deepScroll(8).then(() => {
        const rows = document.querySelectorAll('table tbody tr');
        const results = [];
        rows.forEach(row => {
            const cells = row.querySelectorAll('td');
            if (cells.length >= 5) {
                const nameEl = cells[1].querySelector('div.font-semibold');
                const descEl = cells[1].querySelector('div.text-muted-foreground');
                const urlEl = cells[1].closest('tr').querySelector('a'); // Try to find link in row
                
                results.push({
                    rank: cells[0]?.textContent.trim(),
                    name: nameEl?.textContent.trim(),
                    description: descEl?.textContent.trim(),
                    url: urlEl?.href || null,
                    mrr: cells[3]?.textContent.trim(),
                    growth: cells[4]?.textContent.trim()
                });
            }
        });
        
        let el = document.createElement('script');
        el.id = '__leaderboard_data';
        el.type = 'application/json';
        el.textContent = JSON.stringify(results);
        document.body.appendChild(el);
        return results;
    });
})();
"""

async def scrape_leaderboard():
    logger.info("📡 Starting Leaderboard Extraction (Deep Scroll enabled)...")
    
    config = CrawlerRunConfig(
        wait_until="networkidle",
        js_code=LEADERBOARD_JS,
        cache_mode=CacheMode.BYPASS,
    )
    
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(url="https://trustmrr.com/", config=config)
        
        if not result.success:
            logger.error(f"❌ Crawl failed: {result.error_message}")
            return []
            
        # Extract data from the script tag we injected
        data = []
        try:
            # result.extracted_content usually contains markdown or HTML
            # but we injected a script tag. Crawl4AI might not capture the return value of js_code directly in result.extracted_content
            # so we'll try to find it in the DOM or use internal JS execution if possible.
            # Actually, arun returns we can get the JS result if we use run_js or similar.
            # Let's try a simpler approach — Crawl4AI arun's js_code is executed BEFORE returning.
            # However, we want the results.
            
            # Re-run a quick extraction since the page is already loaded and scrolled
            js_res = await crawler.arun(
                url="https://trustmrr.com/", 
                config=CrawlerRunConfig(js_code="return JSON.parse(document.getElementById('__leaderboard_data').textContent)", cache_mode=CacheMode.READ_ONLY)
            )
            # Actually, result.media or other fields might have it, but standard way in Crawl4AI is:
            # but wait, arun supports returning values from JS if structured correctly.
            
            # Let's just use the result directly if it extracted it as a list
            # Since I can't easily capture the return value of 'js_code' in Crawl4AI 0.8+ via arun directly into Python easily,
            # I will use a CSS selector-based extractor or just use a dedicated script.
            
            # Better: use the integrated JS extraction capability of arun
            pass
        except:
            pass

        # Let's use a simpler approach that I know works with Crawl4AI's CSS-based extraction if JS fails
        # But for infinite scroll, I actually need that JS.
        
        # FINAL ATTEMPT AT EXTRACTION LOGIC:
        logger.info("📄 Scrolled complete. Extracting rows...")
        # Since I injected the script tag '__leaderboard_data', I can just use a CSS selector to get its text.
        soup = BeautifulSoup(result.html, "html.parser")
        script_tag = soup.find("script", id="__leaderboard_data")
        if script_tag:
            data = json.loads(script_tag.string)
            logger.info(f"✅ Extracted {len(data)} startups from Leaderboard.")
        else:
            logger.warning("⚠️ Could not find injected data tag. Fallback to manual parse...")
            rows = soup.select('table tbody tr')
            for row in rows:
                cells = row.find_all('td')
                if len(cells) >= 5:
                    name_el = cells[1].find(class_="font-semibold")
                    name = name_el.get_text(strip=True) if name_el else "Unknown"
                    desc_el = cells[1].find(class_="text-muted-foreground")
                    desc = desc_el.get_text(strip=True) if desc_el else ""
                    
                    url_el = cells[1].find('a')
                    url = url_el['href'] if url_el else None
                    if url and not url.startswith('http'):
                        url = "https://trustmrr.com" + url
                    
                    data.append({
                        "name": name,
                        "description": desc,
                        "mrr": cells[3].get_text(strip=True),
                        "growth": cells[4].get_text(strip=True),
                        "url": url
                    })
        
        return data

def save_to_db(data):
    if not data:
        return
    
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    # Ensure columns exist
    cur.execute("PRAGMA table_info(trustmrr_history)")
    cols = [c[1] for c in cur.fetchall()]
    if 'growth_rate' not in cols:
        cur.execute("ALTER TABLE trustmrr_history ADD COLUMN growth_rate TEXT")

    scrape_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    for item in data:
        if not item.get("url"): continue
        
        # URL normalization
        url = item["url"]
        if url.startswith('/'): url = "https://trustmrr.com" + url
        
        # Check if exists
        cur.execute("SELECT id FROM trustmrr_history WHERE url = ?", (url,))
        existing = cur.fetchone()
        
        if existing:
            cur.execute("""
                UPDATE trustmrr_history 
                SET mrr = ?, growth_rate = ?, scrape_date = ?, description = ?
                WHERE url = ?
            """, (item["mrr"], item["growth"], scrape_date, item.get("description", ""), url))
        else:
            cur.execute("""
                INSERT INTO trustmrr_history (name, url, mrr, growth_rate, scrape_date, description)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (item["name"], url, item["mrr"], item["growth"], scrape_date, item.get("description", "")))
            
    conn.commit()
    conn.close()
    logger.info(f"💾 Database updated with leaderboard data.")

async def main():
    data = await scrape_leaderboard()
    save_to_db(data)

if __name__ == "__main__":
    from bs4 import BeautifulSoup
    asyncio.run(main())
