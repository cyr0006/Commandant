# This script initializes the SQLite database for the Commandant bot.

import sqlite3
import os

os.makedirs("db", exist_ok=True)

conn = sqlite3.connect("db/commandant.db")
cursor = conn.cursor()

cursor.executescript("""
    CREATE TABLE IF NOT EXISTS goal_records (
        user_id TEXT,
        username TEXT,
        date TEXT,
        status TEXT DEFAULT '',
        PRIMARY KEY (user_id, date)
    );

    CREATE TABLE IF NOT EXISTS metadata (
        key TEXT PRIMARY KEY,
        value TEXT
    );

    CREATE TABLE IF NOT EXISTS user_facts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        username TEXT NOT NULL,
        fact TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
""")

conn.commit()
conn.close()
print("Database created successfully.")