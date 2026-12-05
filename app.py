from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from datetime import date

app = Flask(__name__)
app.secret_key = "campusconnect-secret-key"
DB = "campusconnect.db"

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        register_no TEXT UNIQUE NOT NULL,
        department TEXT NOT NULL,
        year TEXT NOT NULL,
        email TEXT
    );

    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_name TEXT NOT NULL,
        event_type TEXT NOT NULL,
        event_date TEXT NOT NULL,
        venue TEXT NOT NULL,
        coordinator TEXT NOT NULL,
        seats INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS registrations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        event_id INTEGER NOT NULL,
        registered_on TEXT NOT NULL,
        UNIQUE(student_id, event_id),
        FOREIGN KEY(student_id) REFERENCES students(id),
        FOREIGN KEY(event_id) REFERENCES events(id)
    );

    CREATE TABLE IF NOT EXISTS volunteers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        event_id INTEGER NOT NULL,
        role TEXT NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY(student_id) REFERENCES students(id),
        FOREIGN KEY(event_id) REFERENCES events(id)
    );
    """)
    conn.commit()
    conn.close()

@app.route("/")
def dashboard():
    conn = db()
    stats = {
        "students": conn.execute("SELECT COUNT(*) FROM students").fetchone()[0],
        "events": conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
        "registrations": conn.execute("SELECT COUNT(*) FROM registrations").fetchone()[0],
        "volunteers": conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0]
    }
    events = conn.execute("""
        SELECT e.*, COUNT(r.id) AS registered
        FROM events e LEFT JOIN registrations r ON e.id = r.event_id
        GROUP BY e.id ORDER BY e.event_date
    """).fetchall()
    conn.close()
    return render_template("dashboard.html", stats=stats, events=events)

@app.route("/students", methods=["GET", "POST"])
def students():
    conn = db()
    if request.method == "POST":
        try:
            conn.execute("""INSERT INTO students
                (name, register_no, department, year, email)
                VALUES (?, ?, ?, ?, ?)""",
                (request.form["name"], request.form["register_no"],
                 request.form["department"], request.form["year"],
                 request.form["email"]))
            conn.commit()
            flash("Student added successfully!", "success")
        except sqlite3.IntegrityError:
            flash("Register number already exists.", "error")
        conn.close()
        return redirect(url_for("students"))

    search = request.args.get("search", "")
    rows = conn.execute("""
        SELECT * FROM students
        WHERE name LIKE ? OR register_no LIKE ? OR department LIKE ?
        ORDER BY id DESC
    """, (f"%{search}%", f"%{search}%", f"%{search}%")).fetchall()
    conn.close()
    return render_template("students.html", students=rows, search=search)

@app.route("/events", methods=["GET", "POST"])
def events():
    conn = db()
    if request.method == "POST":
        conn.execute("""INSERT INTO events
            (event_name, event_type, event_date, venue, coordinator, seats)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (request.form["event_name"], request.form["event_type"],
             request.form["event_date"], request.form["venue"],
             request.form["coordinator"], request.form["seats"]))
        conn.commit()
        flash("Event created successfully!", "success")
        conn.close()
        return redirect(url_for("events"))

    rows = conn.execute("SELECT * FROM events ORDER BY event_date").fetchall()
    conn.close()
    return render_template("events.html", events=rows)

@app.route("/register", methods=["GET", "POST"])
def register():
    conn = db()
    if request.method == "POST":
        try:
            event_id = request.form["event_id"]
            student_id = request.form["student_id"]
            event = conn.execute("SELECT seats FROM events WHERE id=?", (event_id,)).fetchone()
            count = conn.execute("SELECT COUNT(*) FROM registrations WHERE event_id=?", (event_id,)).fetchone()[0]
            if count >= event["seats"]:
                flash("This event is full.", "error")
            else:
                conn.execute("""INSERT INTO registrations
                    (student_id, event_id, registered_on) VALUES (?, ?, ?)""",
                    (student_id, event_id, str(date.today())))
                conn.commit()
                flash("Registration completed!", "success")
        except sqlite3.IntegrityError:
            flash("Student is already registered for this event.", "error")
        conn.close()
        return redirect(url_for("register"))

    students = conn.execute("SELECT * FROM students ORDER BY name").fetchall()
    events = conn.execute("SELECT * FROM events ORDER BY event_date").fetchall()
    registrations = conn.execute("""
        SELECT r.id, s.name, s.register_no, e.event_name, r.registered_on
        FROM registrations r
        JOIN students s ON s.id=r.student_id
        JOIN events e ON e.id=r.event_id
        ORDER BY r.id DESC
    """).fetchall()
    conn.close()
    return render_template("register.html", students=students, events=events, registrations=registrations)

@app.route("/volunteers", methods=["GET", "POST"])
def volunteers():
    conn = db()
    if request.method == "POST":
        conn.execute("""INSERT INTO volunteers
            (student_id, event_id, role, status) VALUES (?, ?, ?, ?)""",
            (request.form["student_id"], request.form["event_id"],
             request.form["role"], request.form["status"]))
        conn.commit()
        flash("Volunteer added successfully!", "success")
        conn.close()
        return redirect(url_for("volunteers"))

    students = conn.execute("SELECT * FROM students ORDER BY name").fetchall()
    events = conn.execute("SELECT * FROM events ORDER BY event_date").fetchall()
    rows = conn.execute("""
        SELECT v.*, s.name, s.register_no, e.event_name
        FROM volunteers v
        JOIN students s ON s.id=v.student_id
        JOIN events e ON e.id=v.event_id
        ORDER BY v.id DESC
    """).fetchall()
    conn.close()
    return render_template("volunteers.html", students=students, events=events, volunteers=rows)

@app.route("/delete/<table>/<int:item_id>")
def delete_item(table, item_id):
    allowed = {"students", "events", "registrations", "volunteers"}
    if table not in allowed:
        return "Invalid table", 400
    conn = db()
    conn.execute(f"DELETE FROM {table} WHERE id=?", (item_id,))
    conn.commit()
    conn.close()
    flash("Record deleted.", "success")
    return redirect(request.referrer or url_for("dashboard"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
