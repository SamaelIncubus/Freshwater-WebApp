
import sqlite3
import csv
import os

print("Starting database setup...")
print("Current directory:", os.getcwd())

# Check CSV file
csv_path = "static/data/Fresh.csv"

if not os.path.exists(csv_path):
    raise FileNotFoundError(f"Cannot find CSV file: {csv_path}")

# Connect to database
conn = sqlite3.connect("database.db")
cursor = conn.cursor()

try:
    # Create table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fresh (
        FRESH_ID INTEGER PRIMARY KEY,
        SPECIES_ID INTEGER,
        SPECIES_NAME TEXT,
        LATIN_NAME TEXT,
        FISH_LENGTH REAL,
        SITE_PARENT_NAME TEXT,
        EVENT_DATE TEXT
    )
    """)

    print("Table created successfully.")

    # Import CSV
    with open(csv_path, "r", encoding="utf-8-sig",
              newline="") as file:

        reader = csv.DictReader(file)

        print("CSV columns:", reader.fieldnames)

        for row in reader:
            cursor.execute("""
                INSERT INTO fresh
                (FRESH_ID, SPECIES_ID, SPECIES_NAME,
                 LATIN_NAME, FISH_LENGTH,
                 SITE_PARENT_NAME, EVENT_DATE)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                row["FRESH_ID"],
                row["SPECIES_ID"],
                row["SPECIES_NAME"],
                row["LATIN_NAME"],
                row["FISH_LENGTH"],
                row["SITE_PARENT_NAME"],
                row["EVENT_DATE"]
            ))

    conn.commit()

    print("Data imported successfully!")

    cursor.execute("SELECT COUNT(*) FROM fresh")
    print("Total records:", cursor.fetchone()[0])

except Exception as e:
    conn.rollback()
    print("ERROR:", e)

finally:
    conn.close()
    print("Database connection closed.")
