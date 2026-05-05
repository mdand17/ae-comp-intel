import sqlite3

DB_NAME = "competitive_intel.db"


def setup_database():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT UNIQUE,
            source TEXT,
            published_date TEXT,
            raw_text TEXT,
            classification TEXT,
            category TEXT,
            company TEXT,
            importance TEXT,
            summary TEXT,
            so_what TEXT,
            competitive_threat REAL,
            client_impact REAL,
            market_signal REAL,
            differentiation_risk REAL,
            weighted_score REAL,
            priority TEXT,
            featured INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    print(f"Database created successfully: {DB_NAME}")


if __name__ == "__main__":
    setup_database()
