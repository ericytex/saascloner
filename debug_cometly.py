import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from bs4 import BeautifulSoup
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
                    if (Array.isArray(v) && v.length > 2 && v[0] && ('date' in v[0] || 'month' in v[0] || 'revenue' in v[0])) {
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

                    const areaPaths = document.querySelectorAll('.recharts-area-curve');
                    if (areaPaths.length > 0) {
                        let curvePath = null;
                        for (const p of areaPaths) {
                            if (!p.getAttribute('stroke-dasharray')) { curvePath = p; break; }
                        }
                        if (!curvePath) curvePath = areaPaths[areaPaths.length - 1];
                        
                        const d = curvePath.getAttribute('d') || '';
                        const coords = [];
                        const re = /([MCL])\s*([\d.]+),([\d.]+)/g;
                        let match;
                        while ((match = re.exec(d)) !== null) {
                            coords.push({ x: parseFloat(match[2]), y: parseFloat(match[3]) });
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

async def test():
    browser_cfg = BrowserConfig(browser_type="chromium", headless=True)
    run_cfg = CrawlerRunConfig(
        js_code=[JS_EXTRACT], # PASS AS LIST OF STRINGS JUST IN CASE
        wait_for="js:() => { return window.__NEXT_DATA__ !== undefined || document.querySelector('.recharts-surface') !== null; }",
        delay_before_return_html=2.0,
        cache_mode=CacheMode.BYPASS,
        page_timeout=30000
    )
    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        result = await crawler.arun(url="https://trustmrr.com/startup/cometly", config=run_cfg)
        
        if result.html:
            soup = BeautifulSoup(result.html, "html.parser")
            tag = soup.find(id="__trustmrr_extracted")
            if tag and tag.string:
                with open("cometly_next_data.json", "w") as f:
                    f.write(tag.string)
                print("next data saved to cometly_next_data.json!")
            else:
                print("Tag not found in DOM!")
                nd = soup.find(id="__NEXT_DATA__")
                if nd: print("Next data exists!")
        print("Error:", result.error_message)

if __name__ == "__main__":
    asyncio.run(test())
