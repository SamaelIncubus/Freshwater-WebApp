from flask import Flask, render_template, redirect, url_for, request, jsonify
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


@app.route("/catalogue/")
def catalogue():
    return render_template("catalogue/catalogue.html")

@app.route("/catalogue/specie")
def catalogue_specie():
    return render_template("catalogue/catalogue_specie.html")
#@app.route("/catalogue/<specie>")
#def catalogue_specie(int: SPECIES_ID):
#   return render_template("catalogue/catalogue_specie.html")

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