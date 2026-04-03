# TrustMRR Intelligence Platform v5 🚀

An ultra-robust, full-stack intelligence engine designed for deep extraction and analysis of SaaS marketplace data from trustmrr.com.

## 🏗️ Platform Overview

TrustMRR Intelligence has evolved from a simple scraper into a comprehensive market research ecosystem:

- **Scraper Engine (v5):** Asynchronous, bot-evading crawler with specialized infinite-scroll support for leaderboards and deep-page metadata extraction.
- **Intelligence API (FastAPI):** A high-performance REST backend that orchestrates background scrapes, manages data persistence, and serves analytics.
- **Market Dashboard (Next.js):** A premium, high-fidelity UI for visualizing SaaS trends, growth analytics, and individual startup deep-dives.

## 🔥 Key Enhancements in v5

- **Deep Metadata Extraction:** Goes beyond basic MRR to capture all-time revenue, global rank, active subscriptions, founder social metrics (handles/followers), and technical stack details (Frontend/Backend).
- **Stealth Intelligence:** Integrated `Crawl4AI` + `CloakBrowser` armature to bypass advanced bot detection and handle complex JS-heavy infinite scrolls.
- **Unified SQL Persistence:** Full transition from static CSV/JSON files to a robust SQLite database with automated schema evolution and smart record merging.
- **Interactive Trend Analytics:** Real-time generation of market trends, category breakdowns, and growth comparisons across thousands of SaaS startups.
- **Live Scrape Control:** Trigger and monitor deep sweeps directly from the dashboard with micro-animation progress tracking.

## 🛠️ Quick Start

The platform is designed for one-click deployment using the unified start script.

### 1. Requirements
Ensure you have Python 3, Node.js, and potential dependencies installed:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd dashboard && npm install && cd ..
```

### 2. Launching the Platform
Run the unified orchestrator script to start both the API and the Dashboard:
```bash
./run_platform.sh
```
- **Intelligence Dashboard:** [http://localhost:3000](http://localhost:3000)
- **FastAPI Documentation:** [http://localhost:8002/docs](http://localhost:8002/docs)

## 📁 Project Structure

- `api/main.py` — The core logic, DB management, and REST endpoints.
- `dashboard/` — The Next.js frontend source and UI components.
- `scrape_leaderboard.py` — Specialized infinite-scroll crawler for the homepage.
- `scraper.py` — The main sweep logic for deep-page investigation.
- `results/` — Home of the `trustmrr_database.db` and historical exports.

## 📊 Output & Analysis
Processed data is indexed directly into SQLite. The dashboard provides a "Premium Market" view with high-density cards and a slide-over intelligence panel for deep-diving into individual startup metrics.

# saascloner
