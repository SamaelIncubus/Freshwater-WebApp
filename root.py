from flask import Flask, render_template, redirect, url_for, jsonify
import sqlite3
import os

app = Flask(__name__)

#MIRAR
DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "database.db"
)

#MIRAR
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def home():
    return render_template("home.html")


@app.route("/dashboard/")
def dashboard():
    return render_template("dashboard.html")


# Add/replace these catalogue routes in root.py.
# Keep your existing get_db_connection() function.
from flask import render_template, redirect, url_for

CATALOGUE_IMAGES = {
    151: "barbel.png",
    312: "brook_lamprey_ammocoete.jpg",
    111: "brown_trout.jpg",
    152: "chub.jpg",
    153: "dace.jpg",
    241: "european_eel.png",
    154: "grayling.jpg",
    193: "gudgeon.jpg",
    211: "perch.jpg",
    213: "pike.jpg",
    194: "roach.jpg",
    198: "ruffe.jpg",
    199: "silver_bream.jpg",
}

@app.route("/catalogue/")
def catalogue():
    return redirect(url_for("catalogue_species"))

@app.route("/catalogue/specie")
def catalogue_species():
    conn = get_db_connection()
    try:
        species = conn.execute("""
            SELECT SPECIES_ID, SPECIES_NAME, LATIN_NAME
            FROM fresh
            GROUP BY SPECIES_ID, SPECIES_NAME, LATIN_NAME
            ORDER BY SPECIES_NAME
        """).fetchall()
        return render_template(
            "catalogue/catalogue_specie.html",
            species=species,
            catalogue_images=CATALOGUE_IMAGES
        )
    finally:
        conn.close()


@app.route("/catalogue/specie/<int:species_id>")
def species_detail(species_id):
    conn = get_db_connection()
    try:
        species = conn.execute("""
            SELECT
                f.SPECIES_ID,
                f.SPECIES_NAME,
                f.LATIN_NAME,
                AVG(f.FISH_LENGTH) AS average_length,
                COUNT(f.FISH_LENGTH) AS fish_count,
                d.description
            FROM fresh f
            LEFT JOIN species_details d
                ON f.SPECIES_ID = d.species_id
            WHERE f.SPECIES_ID = ?
            GROUP BY
                f.SPECIES_ID,
                f.SPECIES_NAME,
                f.LATIN_NAME,
                d.description
        """, (species_id,)).fetchone()

        if species is None:
            return "Species not found", 404

        return render_template(
            "catalogue/catalogue_specie_detail.html",
            species=species,
            image_filename=CATALOGUE_IMAGES.get(species_id)
        )
    finally:
        conn.close()


@app.route("/log_in")
def log_in():
    return render_template("crud/log_in.html")

@app.route("/crud")
def crud():
    return redirect (url_for ("log_in"))
#return render_template("crud/crud.html")

@app.route("/crud/location")
def crud_location():
    return render_template("crud/crud_location.html")

@app.route("/crud/catalogue")
def crud_catalogue():
    return render_template("crud/crud_catalogue.html")

@app.route("/crud/specie")
def crud_specie():
    return render_template("crud/crud_specie.html")

@app.route("/crud/user")
def crud_user():
    return render_template("crud/crud_user.html")

#MIRAR
@app.route("/api/fish-lengths")
def fish_lengths():

    conn = get_db_connection()

    try:
        data = conn.execute("""
            SELECT
                SPECIES_NAME,
                SITE_PARENT_NAME,
                AVG(FISH_LENGTH) AS average_length,
                COUNT(FISH_LENGTH) AS fish_count
            FROM fresh
            WHERE FISH_LENGTH IS NOT NULL
            GROUP BY SPECIES_NAME, SITE_PARENT_NAME
            ORDER BY SPECIES_NAME, SITE_PARENT_NAME
        """).fetchall()

        results = [
            {
                "species": row["SPECIES_NAME"],
                "location": row["SITE_PARENT_NAME"],
                "average_length": round(row["average_length"], 2),
                "fish_count": row["fish_count"]
            }
            for row in data
        ]

        return jsonify(results)

    finally:
        conn.close()