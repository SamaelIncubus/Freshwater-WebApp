from flask import (
    Flask, render_template, redirect, url_for,
    request, jsonify, session, flash,
    send_from_directory, make_response
)
from functools import wraps
from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)

import sqlite3
import os

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "change-this-to-a-long-random-secret"
)

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access the administration area.")
            return redirect(url_for("log_in"))

        return view(*args, **kwargs)

    return wrapped_view

def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):

        if "user_id" not in session:
            flash("Please log in to continue.")
            return redirect(url_for("log_in"))

        if session.get("role") != "admin":
            flash("You do not have permission to access this page.")
            return redirect(url_for("crud"))

        return view(*args, **kwargs)

    return wrapped_view

DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "database.db"
)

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


@app.route("/log_in", methods=["GET", "POST"])
def log_in():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()

        try:
            user = conn.execute("""
                SELECT user_id, username, password_hash, role
                FROM users
                WHERE username = ?
            """, (username,)).fetchone()
        finally:
            conn.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            return redirect(url_for("crud"))

        flash("Incorrect username or password.")

    return render_template("crud/log_in.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("log_in"))

@app.route("/crud")
@login_required
def crud():
    return render_template("crud/crud_selector.html")

@app.route("/crud/count")
@login_required
def crud_count():

    conn = get_db_connection()

    try:
        records = conn.execute("""
            SELECT
                FRESH_ID,
                SPECIES_ID,
                SPECIES_NAME,
                LATIN_NAME,
                FISH_LENGTH,
                SITE_PARENT_NAME,
                EVENT_DATE
            FROM fresh
            ORDER BY FRESH_ID DESC
        """).fetchall()

        total_records = conn.execute("""
            SELECT COUNT(*) FROM fresh
        """).fetchone()[0]

    finally:
        conn.close()

    return render_template(
        "crud/count/crud_count.html",
        records=records,
        total_records=total_records
    )

@app.route("/crud/count/add", methods=["POST"])
@login_required
def add_count():

    species_id = request.form.get("species_id")
    fish_length = request.form.get("fish_length", "").strip()
    location = request.form.get("location", "").strip()
    event_date = request.form.get("event_date", "").strip()

    try:
        species_id = int(species_id)
        fish_length = float(fish_length)

        if fish_length <= 0:
            raise ValueError

    except (ValueError, TypeError):
        flash("Please enter a valid species and fish length.")
        return redirect(url_for("crud_count"))

    if not location or not event_date:
        flash("Please complete all sampling record fields.")
        return redirect(url_for("crud_count"))

    conn = get_db_connection()

    try:
        species = conn.execute("""
            SELECT SPECIES_NAME, LATIN_NAME
            FROM fresh
            WHERE SPECIES_ID = ?
            LIMIT 1
        """, (species_id,)).fetchone()

        if species is None:
            flash("The selected species does not exist.")
            return redirect(url_for("crud_count"))

        conn.execute("""
            INSERT INTO fresh (
                SPECIES_ID,
                SPECIES_NAME,
                LATIN_NAME,
                FISH_LENGTH,
                SITE_PARENT_NAME,
                EVENT_DATE
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            species_id,
            species["SPECIES_NAME"],
            species["LATIN_NAME"],
            fish_length,
            location,
            event_date
        ))

        conn.commit()
        flash("Fish sampling record added successfully!")

    finally:
        conn.close()

    return redirect(url_for("crud_count"))

@app.route("/crud/count/<int:fresh_id>/edit", methods=["GET", "POST"])
@login_required
def edit_count(fresh_id):

    conn = get_db_connection()

    try:
        record = conn.execute("""
            SELECT *
            FROM fresh
            WHERE FRESH_ID = ?
        """, (fresh_id,)).fetchone()

        if record is None:
            return "Record not found", 404

        species_options = conn.execute("""
            SELECT
                SPECIES_ID,
                SPECIES_NAME,
                LATIN_NAME
            FROM fresh
            GROUP BY SPECIES_ID, SPECIES_NAME, LATIN_NAME
            ORDER BY SPECIES_NAME
        """).fetchall()

        if request.method == "POST":

            species_id = request.form.get("species_id")
            fish_length = request.form.get("fish_length", "").strip()
            location = request.form.get("location", "").strip()
            event_date = request.form.get("event_date", "").strip()

            try:
                species_id = int(species_id)
                fish_length = float(fish_length)

                if fish_length <= 0:
                    raise ValueError

            except (ValueError, TypeError):
                flash("Please enter a valid species and fish length.")
                return redirect(url_for(
                    "edit_count", fresh_id=fresh_id
                ))

            if not location or not event_date:
                flash("Please complete all sampling record fields.")
                return redirect(url_for(
                    "edit_count", fresh_id=fresh_id
                ))

            species = conn.execute("""
                SELECT SPECIES_NAME, LATIN_NAME
                FROM fresh
                WHERE SPECIES_ID = ?
                LIMIT 1
            """, (species_id,)).fetchone()

            if species is None:
                flash("The selected species does not exist.")
                return redirect(url_for(
                    "edit_count", fresh_id=fresh_id
                ))

            conn.execute("""
                UPDATE fresh
                SET
                    SPECIES_ID = ?,
                    SPECIES_NAME = ?,
                    LATIN_NAME = ?,
                    FISH_LENGTH = ?,
                    SITE_PARENT_NAME = ?,
                    EVENT_DATE = ?
                WHERE FRESH_ID = ?
            """, (
                species_id,
                species["SPECIES_NAME"],
                species["LATIN_NAME"],
                fish_length,
                location,
                event_date,
                fresh_id
            ))

            conn.commit()

            flash("Sampling record updated successfully!")

            return redirect(url_for("crud_count"))

        return render_template(
            "crud/count/crud_count_edit.html",
            record=record,
            species_options=species_options
        )

    finally:
        conn.close()

@app.route("/crud/count/<int:fresh_id>/delete", methods=["POST"])
@login_required
def delete_count(fresh_id):

    conn = get_db_connection()

    try:
        record = conn.execute("""
            SELECT FRESH_ID
            FROM fresh
            WHERE FRESH_ID = ?
        """, (fresh_id,)).fetchone()

        if record is None:
            flash("Sampling record not found.")
            return redirect(url_for("crud_count"))

        conn.execute("""
            DELETE FROM fresh
            WHERE FRESH_ID = ?
        """, (fresh_id,))

        conn.commit()

        flash("Sampling record deleted successfully.")

    finally:
        conn.close()

    return redirect(url_for("crud_count"))


@app.route("/crud/specie")
@login_required
def crud_specie():

    conn = get_db_connection()

    try:
        species = conn.execute("""
            SELECT
                f.SPECIES_ID,
                f.SPECIES_NAME,
                f.LATIN_NAME,
                d.description
            FROM (
                SELECT
                    SPECIES_ID,
                    SPECIES_NAME,
                    LATIN_NAME
                FROM fresh
                GROUP BY
                    SPECIES_ID,
                    SPECIES_NAME,
                    LATIN_NAME
            ) AS f
            LEFT JOIN species_details AS d
                ON f.SPECIES_ID = d.species_id
            ORDER BY f.SPECIES_NAME
        """).fetchall()

    finally:
        conn.close()

    return render_template(
        "crud/specie/crud_specie.html",
        species=species
    )

@app.route("/crud/specie/<int:species_id>", methods=["GET", "POST"])
@login_required
def edit_species(species_id):

    conn = get_db_connection()

    try:
        # Get the selected species and its description
        species = conn.execute("""
            SELECT
                f.SPECIES_ID,
                f.SPECIES_NAME,
                f.LATIN_NAME,
                d.description
            FROM (
                SELECT
                    SPECIES_ID,
                    SPECIES_NAME,
                    LATIN_NAME
                FROM fresh
                GROUP BY
                    SPECIES_ID,
                    SPECIES_NAME,
                    LATIN_NAME
            ) AS f
            LEFT JOIN species_details AS d
                ON f.SPECIES_ID = d.species_id
            WHERE f.SPECIES_ID = ?
        """, (species_id,)).fetchone()

        # Check whether the species exists
        if species is None:
            return "Species not found", 404

        # Save the description when the form is submitted
        if request.method == "POST":

            description = request.form.get(
                "description", ""
            ).strip()

            conn.execute("""
                INSERT INTO species_details
                    (species_id, description)
                VALUES (?, ?)
                ON CONFLICT(species_id)
                DO UPDATE SET
                    description = excluded.description
            """, (species_id, description))

            conn.commit()

            flash("Species description updated successfully!")

            return redirect(url_for(
                "edit_species",
                species_id=species_id
            ))

        return render_template(
            "crud/specie/crud_specie_edit.html",
            species=species
        )

    finally:
        conn.close()

@app.route("/crud/user")
@admin_required
def crud_user():

    conn = get_db_connection()

    try:
        users = conn.execute("""
            SELECT user_id, username, role
            FROM users
            ORDER BY username
        """).fetchall()

    finally:
        conn.close()

    return render_template(
        "crud/user/crud_user.html",
        users=users
    )

@app.route("/crud/user/add", methods=["POST"])
@admin_required
def add_user():

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "user")

    if not username or not password:
        flash("Please enter a username and password.")
        return redirect(url_for("crud_user"))

    if role not in ("admin", "user"):
        flash("Invalid user role.")
        return redirect(url_for("crud_user"))

    conn = get_db_connection()

    try:
        password_hash = generate_password_hash(password)

        conn.execute("""
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (username, password_hash, role))

        conn.commit()

        flash("User account created successfully!")

    except sqlite3.IntegrityError:
        flash("That username already exists.")

    finally:
        conn.close()

    return redirect(url_for("crud_user"))

@app.route("/crud/user/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_user(user_id):

    conn = get_db_connection()

    try:
        user = conn.execute("""
            SELECT user_id, username, role
            FROM users
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        if user is None:
            return "User not found", 404

        if request.method == "POST":

            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            role = request.form.get("role", "")

            if not username or role not in ("admin", "user"):
                flash("Please enter a valid username and role.")
                return redirect(url_for("edit_user", user_id=user_id))

            # Prevent an administrator from removing their own admin role
            if user_id == session["user_id"] and role != "admin":
                flash("You cannot remove your own administrator role.")
                return redirect(url_for("edit_user", user_id=user_id))

            if role != "admin" and user["role"] == "admin":
                admin_count = conn.execute("""
                    SELECT COUNT(*) FROM users WHERE role = 'admin'
                """).fetchone()[0]

                if admin_count <= 1:
                    flash("You cannot remove the last administrator.")
                    return redirect(url_for("edit_user", user_id=user_id))

            if password:
                password_hash = generate_password_hash(password)

                conn.execute("""
                    UPDATE users
                    SET username = ?, password_hash = ?, role = ?
                    WHERE user_id = ?
                """, (username, password_hash, role, user_id))

            else:
                conn.execute("""
                    UPDATE users
                    SET username = ?, role = ?
                    WHERE user_id = ?
                """, (username, role, user_id))

            conn.commit()

            # Keep the session username and role up to date
            if user_id == session["user_id"]:
                session["username"] = username
                session["role"] = role

            flash("User account updated successfully!")

            return redirect(url_for("crud_user"))

        return render_template(
            "crud/user/crud_user_edit.html",
            user=user
        )

    except sqlite3.IntegrityError:
        flash("That username is already in use.")
        return redirect(url_for("edit_user", user_id=user_id))

    finally:
        conn.close()

@app.route("/crud/user/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id):

    if user_id == session["user_id"]:
        flash("You cannot delete your own account.")
        return redirect(url_for("crud_user"))

    conn = get_db_connection()

    try:
        user = conn.execute("""
            SELECT user_id, role
            FROM users
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        if user is None:
            flash("User not found.")
            return redirect(url_for("crud_user"))

        if user["role"] == "admin":
            admin_count = conn.execute("""
                SELECT COUNT(*) FROM users WHERE role = 'admin'
            """).fetchone()[0]

            if admin_count <= 1:
                flash("You cannot delete the last administrator.")
                return redirect(url_for("crud_user"))

        conn.execute("""
            DELETE FROM users
            WHERE user_id = ?
        """, (user_id,))

        conn.commit()

        flash("User account deleted successfully.")

    finally:
        conn.close()

    return redirect(url_for("crud_user"))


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

@app.route("/api/offline-species")
def offline_species():
    conn = get_db_connection()

    try:
        species = conn.execute("""
            SELECT
                f.SPECIES_ID AS species_id,
                f.SPECIES_NAME AS species_name,
                f.LATIN_NAME AS latin_name,
                AVG(f.FISH_LENGTH) AS average_length,
                COUNT(f.FISH_LENGTH) AS fish_count,
                d.description AS description
            FROM fresh AS f
            LEFT JOIN species_details AS d
                ON f.SPECIES_ID = d.species_id
            GROUP BY
                f.SPECIES_ID,
                f.SPECIES_NAME,
                f.LATIN_NAME,
                d.description
            ORDER BY f.SPECIES_NAME
        """).fetchall()

        offline_species_list = []

        for fish in species:
            species_id = fish["species_id"]

            image_name = CATALOGUE_IMAGES.get(species_id)

            offline_species_list.append({
                "species_id": species_id,
                "species_name": fish["species_name"],
                "latin_name": fish["latin_name"],
                "description": fish["description"],
                "average_length": fish["average_length"],
                "fish_count": fish["fish_count"],
                "image_url": (
                    url_for(
                        "static",
                        filename="images/species/" + image_name
                    )
                    if image_name else None
                ),
                "detail_url": url_for(
                    "species_detail",
                    species_id=species_id
                )
            })

        return jsonify(offline_species_list)

    finally:
        conn.close()

@app.route("/service-worker.js")
def service_worker():
    response = make_response(
        send_from_directory(
            os.path.join(app.root_path, "static"),
            "service-worker.js"
        )
    )

    response.headers["Service-Worker-Allowed"] = "/"

    return response