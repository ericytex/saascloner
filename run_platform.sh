#!/bin/bash

# ── TrustMRR Intelligence Platform — Unified Start Script ─────────────────────

# Ensure the script stops if any part fails
set -e

# Port configuration
API_PORT=8002
FRONTEND_PORT=3000

echo "🚀 Starting TrustMRR Intelligence Platform..."

# ── Clean up previous sessions ────────────────────────────────────────────────
echo "🛑 Killing existing processes on ports $API_PORT and $FRONTEND_PORT..."
fuser -k $API_PORT/tcp 2>/dev/null || true
fuser -k $FRONTEND_PORT/tcp 2>/dev/null || true
pkill -f "uvicorn api.main:app" 2>/dev/null || true

# ── Activate virtual environment ───────────────────────────────────────────────
if [ -d ".venv" ]; then
    echo "🐍 Activating Python virtual environment..."
    source .venv/bin/activate
else
    echo "❌ Virtual environment .venv not found. Please create it first."
    exit 1
fi

# ── Start the FastAPI Backend ─────────────────────────────────────────────────
echo "📡 Starting Intelligence API on http://localhost:$API_PORT..."
# We'll run the API in the background and redirect its output into the terminal
# so you can see the scraper logs live.
python -m uvicorn api.main:app --port $API_PORT --host 0.0.0.0 --log-level info &
API_PID=$!

# Wait for API to warm up
sleep 2

# ── Start the Next.js Frontend ────────────────────────────────────────────────
echo "🎨 Starting Intelligence Dashboard on http://localhost:$FRONTEND_PORT..."
cd dashboard
# Increase header size to handle massive Turbopack-generated internal paths
node --max-http-header-size=32768 node_modules/.bin/next dev --port $FRONTEND_PORT --hostname 0.0.0.0

# After Next.js exits (Ctrl+C), kill the background API
kill $API_PID
echo "👋 Platform stopped."
