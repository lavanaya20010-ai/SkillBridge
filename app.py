
from flask import Flask, request, jsonify, send_from_directory, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path

app = Flask(__name__)
app.secret_key = "skillbridge-demo-secret-key"

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "skillbridge.db"


def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    connection = get_db()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS workers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            skill TEXT NOT NULL,
            area TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS service_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            worker_id INTEGER NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Requested',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES users(id),
            FOREIGN KEY (worker_id) REFERENCES workers(id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            worker_name TEXT NOT NULL,
            rating INTEGER NOT NULL,
            comment TEXT NOT NULL,
            service_request_id INTEGER UNIQUE,
            FOREIGN KEY (service_request_id)
                REFERENCES service_requests(id)
        )
    """)

    # Support an older feedback table created by the previous version.
    columns = [
        row["name"]
        for row in connection.execute("PRAGMA table_info(feedback)")
    ]

    if "service_request_id" not in columns:
        connection.execute(
            "ALTER TABLE feedback ADD COLUMN service_request_id INTEGER"
        )

    connection.commit()
    connection.close()


@app.route("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/<path:filename>")
def files(filename):
    return send_from_directory(BASE_DIR, filename)


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    role = data.get("role", "")
    skill = data.get("skill", "").strip()
    area = data.get("area", "").strip()

    if not name or not email or not password:
        return jsonify({"message": "Please complete all required fields."}), 400

    if role not in ("customer", "worker"):
        return jsonify({"message": "Invalid account type."}), 400

    if role == "worker" and (not skill or not area):
        return jsonify({"message": "Enter your profession and location."}), 400

    if len(password) < 8:
        return jsonify({"message": "Password must contain at least 8 characters."}), 400

    connection = get_db()

    try:
        cursor = connection.execute(
            """INSERT INTO users (name, email, password, role)
               VALUES (?, ?, ?, ?)""",
            (name, email, generate_password_hash(password), role)
        )

        if role == "worker":
            connection.execute(
                """INSERT INTO workers (user_id, skill, area)
                   VALUES (?, ?, ?)""",
                (cursor.lastrowid, skill, area)
            )

        connection.commit()
        return jsonify({"message": "Registration successful!"}), 201

    except sqlite3.IntegrityError:
        return jsonify({"message": "This email is already registered."}), 409

    finally:
        connection.close()


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    role = data.get("role", "")

    if not email or not password or role not in ("customer", "worker"):
        return jsonify({"message": "Please enter all login details."}), 400

    connection = get_db()
    user = connection.execute(
        "SELECT * FROM users WHERE email = ?", (email,)
    ).fetchone()
    connection.close()

    if not user or not check_password_hash(user["password"], password):
        return jsonify({"message": "Invalid email or password."}), 401

    if user["role"] != role:
        return jsonify({"message": "Please select the correct account type."}), 403

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    session["role"] = user["role"]

    return jsonify({
        "message": "Login successful! Welcome, " + user["name"] + ".",
        "name": user["name"],
        "role": user["role"]
    })


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@app.route("/api/me")
def current_user():
    if "user_id" not in session:
        return jsonify({"message": "Please log in."}), 401

    return jsonify({
        "id": session["user_id"],
        "name": session["user_name"],
        "role": session["role"]
    })


# LIST REGISTERED WORKERS
@app.route("/api/workers")
def get_workers():
    connection = get_db()

    workers = connection.execute("""
        SELECT workers.id, users.name, workers.skill, workers.area
        FROM workers
        JOIN users ON workers.user_id = users.id
        ORDER BY users.name
    """).fetchall()

    connection.close()
    return jsonify([dict(worker) for worker in workers])


# CUSTOMER REQUESTS A SERVICE
@app.route("/api/requests", methods=["POST"])
def create_request():
    if session.get("role") != "customer":
        return jsonify({"message": "Customer login required."}), 401

    data = request.get_json(silent=True) or {}

    try:
        worker_id = int(data.get("worker_id"))
    except (TypeError, ValueError):
        return jsonify({"message": "Select a valid worker."}), 400

    description = data.get("description", "").strip()

    connection = get_db()

    worker = connection.execute(
        "SELECT id FROM workers WHERE id = ?", (worker_id,)
    ).fetchone()

    if not worker:
        connection.close()
        return jsonify({"message": "Worker not found."}), 404

    cursor = connection.execute("""
        INSERT INTO service_requests
        (customer_id, worker_id, description)
        VALUES (?, ?, ?)
    """, (session["user_id"], worker_id, description))

    connection.commit()
    request_id = cursor.lastrowid
    connection.close()

    return jsonify({
        "message": "Service request submitted!",
        "request_id": request_id
    }), 201


# VIEW CUSTOMER OR WORKER REQUESTS
@app.route("/api/requests")
def get_requests():
    if "user_id" not in session:
        return jsonify({"message": "Please log in."}), 401

    connection = get_db()

    if session["role"] == "customer":
        requests = connection.execute("""
            SELECT sr.id, sr.description, sr.status, sr.created_at,
                   u.name AS worker_name, w.skill, w.area
            FROM service_requests sr
            JOIN workers w ON sr.worker_id = w.id
            JOIN users u ON w.user_id = u.id
            WHERE sr.customer_id = ?
            ORDER BY sr.id DESC
        """, (session["user_id"],)).fetchall()

    else:
        requests = connection.execute("""
            SELECT sr.id, sr.description, sr.status, sr.created_at,
                   u.name AS customer_name, w.skill, w.area
            FROM service_requests sr
            JOIN workers w ON sr.worker_id = w.id
            JOIN users u ON sr.customer_id = u.id
            WHERE w.user_id = ?
            ORDER BY sr.id DESC
        """, (session["user_id"],)).fetchall()

    connection.close()
    return jsonify([dict(item) for item in requests])


# MARK A REQUEST COMPLETED
@app.route("/api/requests/<int:request_id>/complete", methods=["POST"])
def complete_request(request_id):
    if "user_id" not in session:
        return jsonify({"message": "Please log in."}), 401

    connection = get_db()

    service = connection.execute("""
        SELECT sr.id, sr.status, w.user_id AS worker_user_id,
               sr.customer_id
        FROM service_requests sr
        JOIN workers w ON sr.worker_id = w.id
        WHERE sr.id = ?
    """, (request_id,)).fetchone()

    if not service:
        connection.close()
        return jsonify({"message": "Service request not found."}), 404

    allowed = (
        session["user_id"] == service["customer_id"]
        or session["user_id"] == service["worker_user_id"]
    )

    if not allowed:
        connection.close()
        return jsonify({"message": "You cannot update this request."}), 403

    if service["status"] == "Completed":
        connection.close()
        return jsonify({"message": "This service is already completed."}), 400

    connection.execute(
        "UPDATE service_requests SET status = 'Completed' WHERE id = ?",
        (request_id,)
    )

    connection.commit()
    connection.close()

    return jsonify({"message": "Service marked as completed."})


# SUBMIT FEEDBACK ONLY FOR A COMPLETED CUSTOMER REQUEST
@app.route("/api/feedback", methods=["POST"])
def add_feedback():
    if session.get("role") != "customer":
        return jsonify({"message": "Customer login required."}), 401

    data = request.get_json(silent=True) or {}

    try:
        request_id = int(data.get("request_id"))
        rating = int(data.get("rating"))
    except (TypeError, ValueError):
        return jsonify({"message": "Invalid request or rating."}), 400

    comment = data.get("comment", "").strip()

    if not comment or rating < 1 or rating > 5:
        return jsonify({"message": "Enter a comment and a rating from 1 to 5."}), 400

    connection = get_db()

    service = connection.execute("""
        SELECT sr.id, sr.status, u.name AS worker_name
        FROM service_requests sr
        JOIN workers w ON sr.worker_id = w.id
        JOIN users u ON w.user_id = u.id
        WHERE sr.id = ? AND sr.customer_id = ?
    """, (request_id, session["user_id"])).fetchone()

    if not service:
        connection.close()
        return jsonify({"message": "Service request not found."}), 404

    if service["status"] != "Completed":
        connection.close()
        return jsonify({"message": "Feedback is available after completion."}), 400

    try:
        connection.execute("""
            INSERT INTO feedback
            (worker_name, rating, comment, service_request_id)
            VALUES (?, ?, ?, ?)
        """, (service["worker_name"], rating, comment, request_id))

        connection.commit()

    except sqlite3.IntegrityError:
        connection.close()
        return jsonify({"message": "Feedback has already been submitted."}), 409

    connection.close()
    return jsonify({"message": "Thank you for your feedback!"}), 201


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)
