"""
migrate_db.py — One-time DB migration:
Deduplicates trustmrr_history → one row per unique URL.
Merges all revenue_history points across snapshots into a 
single chronologically-ordered JSON blob on that row.
"""

import sqlite3
import json
from collections import defaultdict

DB = 'results/trustmrr_database.db'

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# ── 1. Ensure revenue_history_json column exists ──────────────────────────────
try:
    cur.execute('ALTER TABLE trustmrr_history ADD COLUMN revenue_history_json TEXT')
    conn.commit()
    print("Added revenue_history_json column")
except sqlite3.OperationalError:
    print("revenue_history_json column already exists — skipping ALTER")

# ── 2. Load all rows grouped by URL ──────────────────────────────────────────
cur.execute('SELECT * FROM trustmrr_history ORDER BY url, id ASC')
all_rows = cur.fetchall()

grouped = defaultdict(list)
for row in all_rows:
    grouped[row['url']].append(dict(row))

print(f"Unique startup URLs found: {len(grouped)}")
print(f"Total rows before dedup: {len(all_rows)}")

# ── 3. For each URL, merge all revenue history points ────────────────────────
for url, rows in grouped.items():
    # Collect all relational revenue_history points across all snapshot IDs
    all_ids = [r['id'] for r in rows]
    placeholders = ','.join('?' * len(all_ids))

    cur.execute(
        f'SELECT data_date as date, revenue FROM revenue_history WHERE snapshot_id IN ({placeholders}) ORDER BY id ASC',
        all_ids
    )
    all_points = [dict(r) for r in cur.fetchall()]

    # Also collect any points already in existing blobs
    for row in rows:
        blob = row.get('revenue_history_json')
        if blob:
            try:
                existing = json.loads(blob)
                all_points.extend(existing)
            except Exception:
                pass

    # Deduplicate points by (date, revenue) pair — keep unique ones ordered
    seen = set()
    merged = []
    for pt in all_points:
        key = (str(pt.get('date', '')), pt.get('revenue', 0))
        if key not in seen:
            seen.add(key)
            merged.append(pt)

    merged_json = json.dumps(merged)

    # Keep strictly the LATEST row's metadata (highest id = most recent scrape)
    canonical = sorted(rows, key=lambda r: r['id'])[-1]
    keep_id = canonical['id']
    delete_ids = [r['id'] for r in rows if r['id'] != keep_id]

    # Update the kept row with merged blob + latest metadata
    cur.execute('''
        UPDATE trustmrr_history 
        SET revenue_history_json = ?
        WHERE id = ?
    ''', (merged_json, keep_id))

    # Delete all duplicate rows for this URL
    if delete_ids:
        cur.execute(
            f'DELETE FROM trustmrr_history WHERE id IN ({",".join("?" * len(delete_ids))})',
            delete_ids
        )

    print(f"  ✓ {canonical.get('name', url)[:40]} — {len(merged)} chart points merged, {len(delete_ids)} duplicate rows deleted")

conn.commit()

# ── 4. Final count ────────────────────────────────────────────────────────────
remaining = cur.execute('SELECT COUNT(*) FROM trustmrr_history').fetchone()[0]
print(f"\nDone! Rows after dedup: {remaining}")
conn.close()
