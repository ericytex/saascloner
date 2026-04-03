import sqlite3
import os

DB_PATH = os.path.join(os.getcwd(), "results", "trustmrr_database.db")

def upgrade():
    if not os.path.exists(DB_PATH):
        print(f"❌ Database not found at {DB_PATH}. Run a scrape first.")
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # List of new columns to add
    new_cols = [
        ("for_sale", "BOOLEAN"),
        ("asking_price_usd", "REAL"),
        ("revenue_multiple", "REAL"),
        ("buyers", "INTEGER"),
        ("offers", "INTEGER"),
        ("all_time_revenue_usd", "REAL"),
        ("mrr_usd", "REAL"),
        ("monthly_revenue_last_30_days_usd", "REAL"),
        ("revenue_change_percent", "REAL"),
        ("active_subscriptions", "INTEGER"),
        ("users", "INTEGER"),
        ("business_type", "TEXT"),
        ("value_proposition", "TEXT"),
        ("problem_solved", "TEXT"),
        ("target_audience", "TEXT"),
        ("pricing_json", "TEXT"),
        ("categories_json", "TEXT"),
        ("verification_source", "TEXT"),
        ("data_verified", "BOOLEAN"),
        ("last_updated_date", "TEXT")
    ]

    print("📡 Upgrading TrustMRR Intelligence Schema...")
    
    for col, dtype in new_cols:
        try:
            cur.execute(f"ALTER TABLE trustmrr_history ADD COLUMN {col} {dtype}")
            print(f"  ✓ Added column: {col}")
        except sqlite3.OperationalError:
            # Column likely already exists
            print(f"  · {col} already exists — skipping")

    conn.commit()
    conn.close()
    print("✅ Schema upgrade complete. Database ready for v6 Deep Intelligence.")

if __name__ == "__main__":
    upgrade()
