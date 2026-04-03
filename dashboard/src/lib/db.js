import sqlite3 from 'sqlite3';
import { open } from 'sqlite';
import path from 'path';

const dbPath = path.resolve(process.cwd(), '../results/trustmrr_database.db');

export async function getDbConnection() {
  return open({ filename: dbPath, driver: sqlite3.Database });
}

export async function getStartups(minMrr = 0, year = null) {
  const db = await getDbConnection();

  let query = `
    SELECT id, name, url, description, mrr, growth_rate, founded, chart_source,
           revenue_history_json
    FROM trustmrr_history
    WHERE CAST(REPLACE(REPLACE(LOWER(mrr), '$', ''), ',', '') AS REAL) >= ?
  `;
  const params = [minMrr];

  if (year) {
    query += ` AND founded LIKE ?`;
    params.push(`%${year}%`);
  }

  // Deduplicate: latest snapshot wins per startup URL
  query += ` GROUP BY url HAVING id = MAX(id)
             ORDER BY CAST(REPLACE(REPLACE(LOWER(mrr), '$', ''), ',', '') AS REAL) DESC`;

  const rows = await db.all(query, params);
  await db.close();

  return rows.map(row => ({
    ...row,
    // Parse the JSON blob → array of { date, revenue } objects
    revenue_history: row.revenue_history_json
      ? JSON.parse(row.revenue_history_json)
      : []
  }));
}

