import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
import json

JS_EXTRACT = r"""
    (() => {
        const result = { founded: null, chart_data: null, source: null };
        try {
            const nd = window.__NEXT_DATA__;
            if (nd) {
                const props = nd.props?.pageProps;
                function findArrays(obj, depth) {
                    if (depth > 5 || !obj || typeof obj !== 'object') return;
                    for (const [k, v] of Object.entries(obj)) {
                        if (Array.isArray(v) && v.length > 2 && v[0] && 'date' in v[0]) {
                            result.chart_data = v;
                            result.source = '__NEXT_DATA__:' + k;
                            return;
                        }
                        if (typeof v === 'object') findArrays(v, depth + 1);
                    }
                }
                if (props) {
                    findArrays(props, 0);
                    if (props.startup?.founded) result.founded = String(props.startup.founded);
                    else if (props.startup?.foundedYear) result.founded = String(props.startup.foundedYear);
                }
            }
        } catch(e) {}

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
                        const curves = document.querySelectorAll('.recharts-area-curve');
                        if (curves.length > 0) {
                            result.chart_data = Array.from(curves).map(c => c.getAttribute('d')).slice(0, 5);
                            result.source = 'svg_raw_d';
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

async def test():
    browser_cfg = BrowserConfig(browser_type="chromium", headless=True)
    run_cfg = CrawlerRunConfig(
        js_code=JS_EXTRACT,
        wait_for="css:.recharts-surface",
        wait_for_timeout=10000,
        delay_before_return_html=2.0,
        cache_mode=CacheMode.BYPASS
    )
    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        result = await crawler.arun(url="https://trustmrr.com/startup/guestreel", config=run_cfg)
        from bs4 import BeautifulSoup
        if result.html:
            soup = BeautifulSoup(result.html, "html.parser")
            tag = soup.find(id="__trustmrr_extracted")
            if tag:
                print("FOUND DOM DATA:", tag.string[:500])
            else:
                print("Tag not found in DOM!")
                print("JS Error:", result.error_message)

if __name__ == "__main__":
    asyncio.run(test())
