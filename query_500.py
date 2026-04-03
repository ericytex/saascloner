import sqlite3

conn = sqlite3.connect('results/trustmrr_database.db')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# Find startups roughly around $500 MRR 
cur.execute('''
    SELECT trustmrr_history.id, trustmrr_history.name, trustmrr_history.mrr 
    FROM trustmrr_history
    JOIN revenue_history ON revenue_history.snapshot_id = trustmrr_history.id
    WHERE CAST(REPLACE(REPLACE(LOWER(trustmrr_history.mrr), '$', ''), ',', '') AS REAL) BETWEEN 400 AND 600
    GROUP BY trustmrr_history.id
    HAVING COUNT(revenue_history.id) > 0
    LIMIT 2
''')
startups = cur.fetchall()

if not startups:
    print("Could not find a startup making exactly around $500 in the recent DB snapshots.")
else:
    for s in startups:
        print(f"\nFound Startup: {s['name']} (MRR: {s['mrr']})")
        # Fetch its revenue history
        cur.execute('SELECT data_date, revenue FROM revenue_history WHERE snapshot_id = ? ORDER BY id ASC', (s['id'],))
        history = cur.fetchall()
        print(f"Total historical data points saved: {len(history)}")
        if history:
            print(f"Date range extracted: from {history[0]['data_date']} to {history[-1]['data_date']}")
            for point in history[:10]: # print first 10
                print(f" - {point['data_date']}: ${point['revenue']}")
            print(" ... (Output truncated)")
            for point in history[-3:]: # print last 3
                print(f" - {point['data_date']}: ${point['revenue']}")

conn.close()
