# Libaries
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

# Initialise the Flask application.
app = Flask(__name__)

# Configure the secret key used to secure session data.
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "change-this-to-a-long-random-secret"
)


# Restrict access to a route to administrator accounts.
def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access the administration area.")
            return redirect(url_for("log_in"))

        return view(*args, **kwargs)

    return wrapped_view

# Restrict access to a route to administrator accounts.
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

# Define the location of the SQLite database file.
DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "database.db"
)

# Establish a connection to the SQLite database.
def get_db_connection():
    conn = sqlite3.connect(DATABASE)

    # The row_factory configuration allows database records
    # to be accessed using column names rather than indexes.
    conn.row_factory = sqlite3.Row
    return conn




# Routes
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/dashboard/")
def dashboard():
    return render_template("dashboard.html")


# Catalogue
# Dictionary of the pictures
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

# Connect to the DB extract species and 
# pass the diccionary for pictures to the template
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

# Connect to the DB extract specific specie and description
# from 2 different tables. Use the diccionary to get the specific picture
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

        # If the extraction of the Specie fail
        if species is None:
            return "Species not found", 404

        return render_template(
            "catalogue/catalogue_specie_detail.html",
            species=species,
            image_filename=CATALOGUE_IMAGES.get(species_id)
        )
    finally:
        conn.close()


# CRUD
@app.route("/log_in", methods=["GET", "POST"])
def log_in():
    # Only if POST require futher treatmeant
    if request.method == "POST":

        # Extract User and Password from DB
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

        # Check if the User and Password match
        if user and check_password_hash(
            user["password_hash"], password
        ):
            # If User and Password Match
            
            # Log in on the session
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            # and redirect to CRUD
            return redirect(url_for("crud"))
        
        # If User and Password doesn't Match display a Flash Message
        flash("Incorrect username or password.")

    # Default treatmeant render Log In
    return render_template("crud/log_in.html")

# Log Out from session, display a Flash Message and redirect out the CRUD
@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("log_in"))

# Require been a session to access
@app.route("/crud")
@login_required
def crud():
    return render_template("crud/crud_selector.html")

# Require been a session to access
@app.route("/crud/count")
@login_required
def crud_count():

    # Connect to the DB extract all record information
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

        # Counts how many records for display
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

# Require been a session to access
@app.route("/crud/count/add", methods=["POST"])
@login_required
def add_count():

    # Extract all the information from the Form
    species_id = request.form.get("species_id")
    fish_length = request.form.get("fish_length", "").strip()
    location = request.form.get("location", "").strip()
    event_date = request.form.get("event_date", "").strip()

    # Verifier
    try:
        # Parse the text fields into  numeric types
        species_id = int(species_id)
        fish_length = float(fish_length)

        # Check Length is natural number and over 0
        if fish_length <= 0:
            raise ValueError
        
    # Display Flash Message Error
    except (ValueError, TypeError):
        flash("Please enter a valid species and fish length.")
        return redirect(url_for("crud_count"))

    if not location or not event_date:
        flash("Please complete all sampling record fields.")
        return redirect(url_for("crud_count"))

    # Try to Insert the data on DB
    conn = get_db_connection()

    # Verifier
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

        # Verified Insert in the DB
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
        # Display a successfull Flash Message
        flash("Fish sampling record added successfully!")

    finally:
        conn.close()

    return redirect(url_for("crud_count"))


# Require been a session to access
@app.route("/crud/count/<int:fresh_id>/edit", methods=["GET", "POST"])
@login_required
def edit_count(fresh_id):

    conn = get_db_connection()

    try:
        # Verifier
        # Verify that the record exist
        record = conn.execute("""
            SELECT *
            FROM fresh
            WHERE FRESH_ID = ?
        """, (fresh_id,)).fetchone()

        # Return a Error is doesn't
        if record is None:
            return "Record not found", 404

        # Extract the data from record id specified if the Record exist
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

            # Give the field from the form values the extrated from DB 
            species_id = request.form.get("species_id")
            fish_length = request.form.get("fish_length", "").strip()
            location = request.form.get("location", "").strip()
            event_date = request.form.get("event_date", "").strip()

            # Verifier
            try:
                # Parse type
                species_id = int(species_id)
                fish_length = float(fish_length)

                # Length is natural and bigger than 0
                if fish_length <= 0:
                    raise ValueError

            # Display Flash Message Error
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

            # Verify that specie ID exist
            species = conn.execute("""
                SELECT SPECIES_NAME, LATIN_NAME
                FROM fresh
                WHERE SPECIES_ID = ?
                LIMIT 1
            """, (species_id,)).fetchone()

            # Display a Flash Message if don't
            if species is None:
                flash("The selected species does not exist.")
                return redirect(url_for(
                    "edit_count", fresh_id=fresh_id
                ))

            # Update the Verify Record 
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

            # Display a successfull Flash Message
            flash("Sampling record updated successfully!")

            return redirect(url_for("crud_count"))

        return render_template(
            "crud/count/crud_count_edit.html",
            record=record,
            species_options=species_options
        )

    finally:
        conn.close()


# Require been a session to access
@app.route("/crud/count/<int:fresh_id>/delete", methods=["POST"])
@login_required
def delete_count(fresh_id):

    conn = get_db_connection()

    # Verifier
    try:
        # Verify that the Record exist
        record = conn.execute("""
            SELECT FRESH_ID
            FROM fresh
            WHERE FRESH_ID = ?
        """, (fresh_id,)).fetchone()

        # Display a Flash Error Message
        if record is None:
            flash("Sampling record not found.")
            return redirect(url_for("crud_count"))

        # Deleted the verify Record
        conn.execute("""
            DELETE FROM fresh
            WHERE FRESH_ID = ?
        """, (fresh_id,))

        conn.commit()

        # Display a successfull Flash Message
        flash("Sampling record deleted successfully.")

    finally:
        conn.close()

    return redirect(url_for("crud_count"))


# Require been a session to access
# Connect to the DB extract all species and 
# pass them to the template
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

# Require been a session to access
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

            # Display a successfull Flash Message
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


# Require been an ADMIN session to access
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


# Require been an ADMIN session to access
@app.route("/crud/user/add", methods=["POST"])
@admin_required
def add_user():

    # Extract all the information from the Form
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "user")

    # Verifer
    # Verify if a field is empty
    if not username or not password:
        flash("Please enter a username and password.")
        return redirect(url_for("crud_user"))

    # Verify if the role is the Enum type
    if role not in ("admin", "user"):
        flash("Invalid user role.")
        return redirect(url_for("crud_user"))
  
    conn = get_db_connection()

    try:
        # Treat the password with Hash
        password_hash = generate_password_hash(password)

        # Insert the new User
        conn.execute("""
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (username, password_hash, role))

        conn.commit()

        # Display a successfull Flash Message
        flash("User account created successfully!")

    except sqlite3.IntegrityError:
        flash("That username already exists.")

    finally:
        conn.close()

    return redirect(url_for("crud_user"))


# Require been an ADMIN session to access
@app.route("/crud/user/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_user(user_id):

    conn = get_db_connection()

    # Verifier
    try:
        # Verify that User exist
        user = conn.execute("""
            SELECT user_id, username, role
            FROM users
            WHERE user_id = ?
        """, (user_id,)).fetchone()

         # Check whether the User exists
        if user is None:
            return "User not found", 404

        if request.method == "POST":

            # Give the field from the form values the extrated from DB 
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            role = request.form.get("role", "")

            # Verifier
            # Verify if the role is the Enum type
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

            # Update the User Record Verify
            # Special treatmeant for password (Hash)
            if password:
                password_hash = generate_password_hash(password)

                conn.execute("""
                    UPDATE users
                    SET username = ?, password_hash = ?, role = ?
                    WHERE user_id = ?
                """, (username, password_hash, role, user_id))

            # Don't require Password treatmeant (Hash)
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

            # Display a successfull Flash Message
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


# Require been an ADMIN session to access
@app.route("/crud/user/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id):

    # Verifier
    if user_id == session["user_id"]:
        flash("You cannot delete your own account.")
        return redirect(url_for("crud_user"))

    conn = get_db_connection()

    try:
        # Verify that the Record exist
        user = conn.execute("""
            SELECT user_id, role
            FROM users
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        # Display a Flash Error Message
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

        # Deleted the verify Record
        conn.execute("""
            DELETE FROM users
            WHERE user_id = ?
        """, (user_id,))

        conn.commit()

        # Display a successfull Flash Message
        flash("User account deleted successfully.")

    finally:
        conn.close()

    return redirect(url_for("crud_user"))




# Retrieve fish length statistics grouped by species and sampling location.
#
# Calculates the average fish length and the total
# number of recorded fish for each species at each location.
#
# The results are returned in JSON format.
@app.route("/api/fish-lengths")
def fish_lengths():

    # Establish a connection to the SQLite database.
    conn = get_db_connection()

    try:
        # Retrieve the average fish length and number of recorded fish,
        # grouped by species and sampling location.
        # Records without a recorded fish length are excluded.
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

        # Convert the database records into a list of dictionaries.
        # Round average fish lengths to two decimal places to make
        # the statistical results easier to read.
        results = [
            {
                "species": row["SPECIES_NAME"],
                "location": row["SITE_PARENT_NAME"],
                "average_length": round(row["average_length"], 2),
                "fish_count": row["fish_count"]
            }
            for row in data
        ]

        # Return the processed statistics as a JSON response.
        return jsonify(results)

    finally:
        # Close the database connection after retrieving the results.
        conn.close()


# Retrieve species information required by the application's offline functionality.
#
# Combines species information with additional descriptions
# and calculates average fish lengths and record counts.
# It also provides image and detail page URLs.
#
# The resulting data is returned in JSON format.
@app.route("/api/offline-species")
def offline_species():
    # Establish a connection to the SQLite database.
    conn = get_db_connection()

    try:
        # Retrieve the species information and associated descriptions.
        # A LEFT JOIN is used to include species even when they do not
        # have an additional description stored in species_details.
        # Average lengths and record counts are calculated for each species.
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

        # Create an empty list to store the processed species information.
        offline_species_list = []

        # Process each species record retrieved from the database.
        for fish in species:
            # Retrieve the species ID to identify its corresponding image.
            species_id = fish["species_id"]

            # Find the image filename using the predefined image dictionary.
            image_name = CATALOGUE_IMAGES.get(species_id)

            # Add the species information and relevant URLs to the list.
            offline_species_list.append({
                "species_id": species_id,
                "species_name": fish["species_name"],
                "latin_name": fish["latin_name"],
                "description": fish["description"],
                "average_length": fish["average_length"],
                "fish_count": fish["fish_count"],
                
                # Generate the URL for the species image.
                # If no image is available, return None instead.
                "image_url": (
                    url_for(
                        "static",
                        filename="images/species/" + image_name
                    )
                    if image_name else None
                ),

                # Generate the URL for the individual species detail page.
                "detail_url": url_for(
                    "species_detail",
                    species_id=species_id
                )
            })

        # Return the complete species list as a JSON response.
        return jsonify(offline_species_list)

    finally:
        # Close the database connection once the data has been retrieved.
        conn.close()


# Serve the application's service worker JavaScript file.
# 
# The service worker supports the application's offline functionality
# by allowing the browser to register and access the required script.
@app.route("/service-worker.js")
def service_worker():

    # Retrieve the service worker file from the static directory
    # and create a Flask response object.
    response = make_response(
        send_from_directory(
            os.path.join(app.root_path, "static"),
            "service-worker.js"
        )
    )

    # Allow the service worker to control pages throughout
    # the application's root directory.
    response.headers["Service-Worker-Allowed"] = "/"

    # Return the response containing the service worker script.
    return response