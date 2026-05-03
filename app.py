from datetime import datetime
import random

from bson.objectid import ObjectId
from flask import Flask, flash, redirect, render_template, request, session, url_for
from pymongo import MongoClient

app = Flask(__name__)
app.secret_key = "yarmik-secret-key"


# MongoDB Connection
client = MongoClient("mongodb://localhost:27017/")
db = client["anonymous_college_confession_db"]

students_col = db["students"]
confessions_col = db["confessions"]
deleted_confessions_col = db["deleted_confessions"]
deleted_other_data_col = db["deleted_other_data"]
solved_problems_col = db["solved_problem"]


# Fixed credentials
FACULTY_USERNAME = "faculty"
FACULTY_PASSWORD = "fac123"
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"


def format_datetime(dt):
    if isinstance(dt, datetime):
        return dt.strftime("%d-%m-%Y %I:%M %p")
    return str(dt) if dt is not None else "N/A"


def generate_student_id():
    while True:
        sid = "STU" + str(random.randint(1000, 9999))
        if students_col.find_one({"student_id": sid}) is None:
            return sid


def generate_confession_cid():
    while True:
        cid = "CID" + str(random.randint(1000, 9999))
        exists_in_active = confessions_col.find_one({"cid": cid}) is not None
        exists_in_solved = solved_problems_col.find_one({"cid": cid}) is not None
        exists_in_deleted = deleted_confessions_col.find_one({"cid": cid}) is not None
        if not exists_in_active and not exists_in_solved and not exists_in_deleted:
            return cid


def get_confession_by_cid(confession_cid):
    normalized_cid = confession_cid.strip().upper()
    confession = confessions_col.find_one({"cid": normalized_cid})
    if confession:
        return confession

    # Backward compatibility for old records without CID.
    try:
        object_id = ObjectId(confession_cid)
    except Exception:
        return None
    return confessions_col.find_one({"_id": object_id})


def require_student():
    return session.get("role") == "student" and session.get("student_id")


def require_faculty():
    return session.get("role") == "faculty"


def require_admin():
    return session.get("role") == "admin"


@app.context_processor
def inject_helpers():
    return {"format_datetime": format_datetime}


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("home"))


# Student Routes
@app.route("/student/register", methods=["GET", "POST"])
def student_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        password = request.form.get("password", "").strip()
        if not name or not password:
            flash("Name and password are required.", "error")
            return redirect(url_for("student_register"))

        sid = generate_student_id()
        students_col.insert_one(
            {
                "name": name,
                "student_id": sid,
                "password": password,
                "created_at": datetime.now(),
            }
        )
        session["new_student_id"] = sid
        flash("Registration successful. Use your Student ID to login.", "success")
        return redirect(url_for("student_login"))
    return render_template("student_register.html")


@app.route("/student/login", methods=["GET", "POST"])
def student_login():
    new_student_id = session.get("new_student_id")

    if request.method == "POST":
        sid = request.form.get("student_id", "").strip().upper()
        password = request.form.get("password", "").strip()
        student = students_col.find_one({"student_id": sid})

        if not student or student.get("password") != password:
            flash("Invalid Student ID or password.", "error")
            return redirect(url_for("student_login"))

        session["role"] = "student"
        session["student_id"] = student["student_id"]
        session["student_name"] = student.get("name", "")
        session.pop("new_student_id", None)
        flash("Student login successful.", "success")
        return redirect(url_for("student_dashboard"))
    return render_template("student_login.html", new_student_id=new_student_id)


@app.route("/student/dashboard", methods=["GET", "POST"])
def student_dashboard():
    if not require_student():
        flash("Please login as student first.", "error")
        return redirect(url_for("student_login"))

    student_id = session["student_id"]

    if request.method == "POST":
        action = request.form.get("action")

        if action == "submit":
            text = request.form.get("confession_text", "").strip()
            if not text:
                flash("Message cannot be empty.", "error")
                return redirect(url_for("student_dashboard"))

            new_cid = generate_confession_cid()
            confessions_col.insert_one(
                {
                    "cid": new_cid,
                    "student_id": student_id,
                    "confession_text": text,
                    "created_at": datetime.now(),
                }
            )
            flash(f"Problem submitted. Your CID is {new_cid}", "success")

        elif action == "delete":
            cid = request.form.get("cid", "").strip().upper()
            target = confessions_col.find_one({"student_id": student_id, "cid": cid})

            if not target:
                try:
                    target = confessions_col.find_one(
                        {"student_id": student_id, "_id": ObjectId(cid)}
                    )
                except Exception:
                    target = None

            if not target:
                flash("Confession not found or does not belong to you.", "error")
            else:
                confessions_col.delete_one({"_id": target["_id"]})
                flash("Confession deleted successfully.", "success")

        return redirect(url_for("student_dashboard"))

    my_confessions = list(confessions_col.find({"student_id": student_id}).sort("created_at", -1))
    other_confessions = list(
        confessions_col.find({"student_id": {"$ne": student_id}}).sort("created_at", -1)
    )
    return render_template(
        "student_dashboard.html",
        my_confessions=my_confessions,
        other_confessions=other_confessions,
        student_name=session.get("student_name", ""),
    )


# Faculty Routes
@app.route("/faculty/login", methods=["GET", "POST"])
def faculty_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if username != FACULTY_USERNAME or password != FACULTY_PASSWORD:
            flash("Invalid faculty credentials.", "error")
            return redirect(url_for("faculty_login"))

        session["role"] = "faculty"
        session["username"] = username
        flash("Faculty login successful.", "success")
        return redirect(url_for("faculty_dashboard"))
    return render_template("faculty_login.html")


@app.route("/faculty/dashboard", methods=["GET", "POST"])
def faculty_dashboard():
    if not require_faculty():
        flash("Please login as faculty first.", "error")
        return redirect(url_for("faculty_login"))

    if request.method == "POST":
        action = request.form.get("action")
        cid = request.form.get("cid", "").strip().upper()

        if action == "delete":
            reason = request.form.get("reason", "").strip()
            if not reason:
                flash("Delete reason is required.", "error")
                return redirect(url_for("faculty_dashboard"))

            target = get_confession_by_cid(cid)
            if not target:
                flash("Confession not found.", "error")
                return redirect(url_for("faculty_dashboard"))

            deleted_confessions_col.insert_one(
                {
                    "cid": target.get("cid", cid),
                    "original_confession_id": str(target["_id"]),
                    "student_id": target.get("student_id"),
                    "confession_text": target.get("confession_text"),
                    "created_at": target.get("created_at"),
                    "deleted_at": datetime.now(),
                    "deleted_by_role": "faculty",
                    "deleted_by_username": session.get("username", FACULTY_USERNAME),
                    "delete_reason": reason,
                }
            )
            confessions_col.delete_one({"_id": target["_id"]})
            flash("Confession deleted and archived successfully.", "success")

        elif action == "solve":
            solved_note = request.form.get("solved_note", "").strip()
            target = get_confession_by_cid(cid)
            if not target:
                flash("Confession not found.", "error")
                return redirect(url_for("faculty_dashboard"))

            solved_problems_col.insert_one(
                {
                    "cid": target.get("cid", cid),
                    "original_confession_id": str(target["_id"]),
                    "student_id": target.get("student_id"),
                    "confession_text": target.get("confession_text"),
                    "created_at": target.get("created_at"),
                    "solved_at": datetime.now(),
                    "solved_by_role": "faculty",
                    "solved_by_username": session.get("username", FACULTY_USERNAME),
                    "solution_note": solved_note,
                }
            )
            confessions_col.delete_one({"_id": target["_id"]})
            flash("Problem moved to solved records successfully.", "success")

        return redirect(url_for("faculty_dashboard"))

    confessions = list(confessions_col.find().sort("created_at", -1))
    solved_records = list(solved_problems_col.find().sort("solved_at", -1))
    return render_template(
        "faculty_dashboard.html", confessions=confessions, solved_records=solved_records
    )


# Admin Routes
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if username != ADMIN_USERNAME or password != ADMIN_PASSWORD:
            flash("Invalid admin credentials.", "error")
            return redirect(url_for("admin_login"))

        session["role"] = "admin"
        session["username"] = username
        flash("Admin login successful.", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin_login.html")


@app.route("/admin/dashboard", methods=["GET", "POST"])
def admin_dashboard():
    if not require_admin():
        flash("Please login as admin first.", "error")
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip().upper()
        reason = request.form.get("reason", "").strip()
        if not student_id or not reason:
            flash("Student ID and delete reason are required.", "error")
            return redirect(url_for("admin_dashboard"))

        student = students_col.find_one({"student_id": student_id})
        if not student:
            flash("Student ID not found.", "error")
            return redirect(url_for("admin_dashboard"))

        student_confessions = list(confessions_col.find({"student_id": student_id}))
        deleted_other_data_col.insert_one(
            {
                "record_type": "student_account",
                "deleted_by_role": "admin",
                "deleted_by_username": session.get("username", ADMIN_USERNAME),
                "delete_reason": reason,
                "deleted_at": datetime.now(),
                "student_data": {
                    "name": student.get("name"),
                    "student_id": student.get("student_id"),
                    "password": student.get("password"),
                    "created_at": student.get("created_at"),
                },
                "linked_confessions": [
                    {
                        "cid": c.get("cid", "N/A"),
                        "confession_id": str(c.get("_id")),
                        "confession_text": c.get("confession_text"),
                        "created_at": c.get("created_at"),
                    }
                    for c in student_confessions
                ],
                "linked_confessions_count": len(student_confessions),
            }
        )

        students_col.delete_one({"student_id": student_id})
        confessions_col.delete_many({"student_id": student_id})
        flash("Student account deleted and archived successfully.", "success")
        return redirect(url_for("admin_dashboard"))

    totals = {
        "students": students_col.count_documents({}),
        "confessions": confessions_col.count_documents({}),
        "solved": solved_problems_col.count_documents({}),
    }
    deleted_confessions = list(deleted_confessions_col.find().sort("deleted_at", -1))
    deleted_other = list(deleted_other_data_col.find().sort("deleted_at", -1))

    return render_template(
        "admin_dashboard.html",
        totals=totals,
        deleted_confessions=deleted_confessions,
        deleted_other=deleted_other,
    )


if __name__ == "__main__":
    app.run(debug=True)
