
import sqlite3
import os

DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "database.db"
)

conn = sqlite3.connect(DATABASE)

conn.execute("""
    CREATE TABLE IF NOT EXISTS species_details (
        species_id INTEGER PRIMARY KEY,
        description TEXT,
        FOREIGN KEY (species_id) REFERENCES fresh(SPECIES_ID)
    )
""")

# Create one details record for each species in the fresh table.
conn.execute("""
    INSERT OR IGNORE INTO species_details (species_id, description)
    SELECT DISTINCT SPECIES_ID, ''
    FROM fresh
    WHERE SPECIES_ID IS NOT NULL
""")

conn.commit()
conn.close()

print("Species details table created successfully!")
