# Anonymous College Confession System 

from pymongo import MongoClient
from datetime import datetime
import random
from bson.objectid import ObjectId

#-------------------------------------- MongoDB Connection
client = MongoClient("mongodb://localhost:27017/")
db = client["anonymous_college_confession_db"]

students_col = db["students"]
confessions_col = db["confessions"]
deleted_confessions_col = db["deleted_confessions"]
deleted_other_data_col = db["deleted_other_data"]
solved_problems_col = db["solved_problem"]

#------------------- Fixed credentials
FACULTY_USERNAME = "faculty"
FACULTY_PASSWORD = "fac123"

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"


# ------------------------------
# Helper functions
# ------------------------------
def generate_student_id():
    # Generate unique ID 
    while True:
        sid = "STU" + str(random.randint(1000, 9999))
        if students_col.find_one({"student_id": sid}) is None:
            return sid


def pause():
    input("\nPress Enter to continue...")


def format_datetime(dt):
    if isinstance(dt, datetime):
        return dt.strftime("%d-%m-%Y %I:%M %p")
    return str(dt)


def print_title(title):
    line = "=" * 52
    print(f"\n{line}")
    print(f"{title.center(52)}")
    print(line)


def print_field(label, value):
    print(f"{label:<16}: {value if value is not None else 'N/A'}")


def print_record_divider():
    print("-" * 52)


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

    # Backward compatibility for old records that were created before CID.
    try:
        object_id = ObjectId(confession_cid)
    except Exception:
        return None
    return confessions_col.find_one({"_id": object_id})


# ------------------------------
# Student module
# ------------------------------
def register_student():
    print("\n--- Student Register ---")
    name = input("Enter your name: ").strip()
    if not name:
        print("Name cannot be empty.")
        return

    password = input("Create password: ").strip()
    if not password:
        print("Password cannot be empty.")
        return

    sid = generate_student_id()
    students_col.insert_one({
        "name": name,
        "student_id": sid,
        "password": password,
        "created_at": datetime.now()
    })
    print(f"Registration successful. Your Student ID: {sid}")

def student_login():
    print("\n--- Student Login ---")
    sid = input("Enter Student ID: ").strip().upper()    #strip : aage piche ki space delete kr deta hai
    password = input("Enter Password: ").strip()
    student = students_col.find_one({"student_id": sid})

    if not student:
        print("Invalid Student ID.")
        return

    if student.get("password") != password:
        print("Invalid password.")
        return

    print(f"Welcome, {student['name']}!")
    student_dashboard(sid)


def submit_confession(student_id):
    print_title("Submit Anonymous Message")
    text = input("Write your Problem: ").strip()
    if not text:
        print("Messages box cannot be empty.")
        return

    new_cid = generate_confession_cid()
    confessions_col.insert_one({
        "cid": new_cid,
        "student_id": student_id,
        "confession_text": text,
        "created_at": datetime.now()
    })
    print("Problem submitted successfully.")
    print_field("Your CID", new_cid)


def view_own_history(student_id):
    print_title("Your Anonymous Messages History")
    confs = list(confessions_col.find({"student_id": student_id}))

    if not confs:
        print("No confessions found.")
        return

    for i, c in enumerate(confs, start=1):
        print_record_divider()
        print(f"Record #{i}")
        print_field("CID", c.get("cid", str(c.get("_id"))))
        print_field("Message", c.get("confession_text", ""))
        print_field("Date", format_datetime(c.get("created_at")))


def view_other_students_confessions(student_id):
    print_title("Other Students' Anonymous Messages")
    confs = list(confessions_col.find({"student_id": {"$ne": student_id}}))

    if not confs:
        print("No confessions available from other students.")
        return

    random.shuffle(confs)
    index = 0

    while index < len(confs):
        chunk = confs[index:index + 5]
        for i, c in enumerate(chunk, start=1):
            print_record_divider()
            print(f"Record #{index + i}")
            print_field("CID", c.get("cid", str(c.get("_id"))))
            print_field("Student ID", c.get("student_id"))
            print_field("Message", c.get("confession_text", ""))
            print_field("Date", format_datetime(c.get("created_at")))

        index += 5
        if index >= len(confs):
            print("\nNo more confessions.")
            break

        more = input("\nView more confessions? (y/n): ").strip().lower()
        if more != "y":
            break


def delete_my_confession(student_id):
    print_title("Delete My Confession")
    cid = input("Enter your CID to delete: ").strip().upper()
    target = confessions_col.find_one({"student_id": student_id, "cid": cid})

    if not target:
        # Backward compatibility for old records saved without CID.
        try:
            target = confessions_col.find_one({
                "student_id": student_id,
                "_id": ObjectId(cid)
            })
        except Exception:
            target = None

    if not target:
        print("Confession not found or does not belong to you.")
        return

    confessions_col.delete_one({"_id": target["_id"]})
    print("Your confession deleted successfully.")


def student_dashboard(student_id):
    while True:
        print("\n=== Student Dashboard ===")
        print("1. Submit Confession")
        print("2. View My Confession History")
        print("3. View Other Students' Confessions")
        print("4. Delete My Confession")
        print("5. Logout")
        choice = input("Choose option: ").strip()

        if choice == "1":
            submit_confession(student_id)
            pause()
        elif choice == "2":
            view_own_history(student_id)
            pause()
        elif choice == "3":
            view_other_students_confessions(student_id)
            pause()
        elif choice == "4":
            delete_my_confession(student_id)
            pause()
        elif choice == "5":
            print("Student logout successful.")
            break
        else:
            print("Invalid choice.")


# ------------------------------
# Faculty module
# ------------------------------
def faculty_login():
    print("\n--- Faculty Login ---")
    username = input("Username: ").strip()
    password = input("Password: ").strip()

    if username == FACULTY_USERNAME and password == FACULTY_PASSWORD:
        print("Faculty login successful.")
        faculty_dashboard()
    else:
        print("Invalid faculty credentials.")


def view_all_confessions():
    print_title("All Student Confessions")
    confs = list(confessions_col.find())

    if not confs:
        print("No confessions available.")
        return

    for i, c in enumerate(confs, start=1):
        print_record_divider()
        print(f"Record #{i}")
        print_field("CID", c.get("cid", str(c.get("_id"))))
        print_field("Student ID", c.get("student_id"))
        print_field("Message", c.get("confession_text", ""))
        print_field("Date", format_datetime(c.get("created_at")))


def delete_confession():
    print_title("Delete Confession")
    cid = input("Enter CID to delete: ").strip().upper()
    reason = input("Enter reason for deletion: ").strip()
    if not reason:
        print("Delete reason is required.")
        return

    target = get_confession_by_cid(cid)

    if not target:
        print("Confession ID not found.")
        return

    deleted_confessions_col.insert_one({
        "cid": target.get("cid", cid),
        "original_confession_id": str(target["_id"]),
        "student_id": target["student_id"],
        "confession_text": target["confession_text"],
        "created_at": target.get("created_at"),
        "deleted_at": datetime.now(),
        "deleted_by_role": "faculty",
        "deleted_by_username": FACULTY_USERNAME,
        "delete_reason": reason
    })

    confessions_col.delete_one({"_id": target["_id"]})
    print("Confession deleted and archived successfully.")


def mark_problem_as_solved():
    print_title("Move Problem To Solved")
    cid = input("Enter CID to mark as solved: ").strip().upper()
    solved_note = input("Enter solution note (optional): ").strip()

    target = get_confession_by_cid(cid)
    if not target:
        print("Confession ID not found.")
        return

    solved_problems_col.insert_one({
        "cid": target.get("cid", cid),
        "original_confession_id": str(target["_id"]),
        "student_id": target["student_id"],
        "confession_text": target["confession_text"],
        "created_at": target.get("created_at"),
        "solved_at": datetime.now(),
        "solved_by_role": "faculty",
        "solved_by_username": FACULTY_USERNAME,
        "solution_note": solved_note
    })

    confessions_col.delete_one({"_id": target["_id"]})
    print("Problem moved to solved_problem collection successfully.")


def view_solved_problems():
    print_title("Solved Problems Records")
    solved_records = list(solved_problems_col.find())

    if not solved_records:
        print("No solved problem records found.")
        return

    for i, record in enumerate(solved_records, start=1):
        print_record_divider()
        print(f"Record #{i}")
        print_field("CID", record.get("cid", "N/A"))
        print_field("Student ID", record.get("student_id", "N/A"))
        print_field("Message", record.get("confession_text", ""))
        print_field("Created At", format_datetime(record.get("created_at")))
        print_field("Solved At", format_datetime(record.get("solved_at")))
        print_field("Solved By", record.get("solved_by_username", "N/A"))
        print_field("Solution Note", record.get("solution_note", ""))


def view_all_deleted_records():
    print_title("All Deleted Records")

    deleted_confessions = list(deleted_confessions_col.find())
    deleted_other = list(deleted_other_data_col.find())

    print("\nDeleted Confessions")
    if not deleted_confessions:
        print("No deleted confession records found.")
    else:
        for i, record in enumerate(deleted_confessions, start=1):
            print_record_divider()
            print(f"Record #{i}")
            print_field("CID", record.get("cid", "N/A"))
            print_field("Student ID", record.get("student_id", "N/A"))
            print_field("Message", record.get("confession_text", ""))
            print_field("Delete Reason", record.get("delete_reason", ""))
            print_field("Deleted By", record.get("deleted_by_username", "N/A"))
            print_field("Deleted At", format_datetime(record.get("deleted_at")))

    print("\nOther Deleted Data")
    if not deleted_other:
        print("No other deleted records found.")
        return

    for i, record in enumerate(deleted_other, start=1):
        student_data = record.get("student_data", {})
        print_record_divider()
        print(f"Record #{i}")
        print_field("Record Type", record.get("record_type", "N/A"))
        print_field("Student ID", student_data.get("student_id", "N/A"))
        print_field("Student Name", student_data.get("name", "N/A"))
        print_field("Delete Reason", record.get("delete_reason", ""))
        print_field("Deleted By", record.get("deleted_by_username", "N/A"))
        print_field("Deleted At", format_datetime(record.get("deleted_at")))
        print_field("Confessions", record.get("linked_confessions_count", 0))


def faculty_dashboard():
    while True:
        print_title("Faculty Dashboard")
        print("1. View All Confessions")
        print("2. Delete Confession")
        print("3. Mark Problem As Solved")
        print("4. View Solved Problems Records")
        print("5. Logout")
        choice = input("Choose option: ").strip()

        if choice == "1":
            view_all_confessions()
            pause()
        elif choice == "2":
            delete_confession()
            pause()
        elif choice == "3":
            mark_problem_as_solved()
            pause()
        elif choice == "4":
            view_solved_problems()
            pause()
        elif choice == "5":
            print("Faculty logout successful.")
            break
        else:
            print("Invalid choice.")


# ------------------------------
# Admin module
# ------------------------------
def admin_login():
    print("\n--- Admin Login ---")
    username = input("Username: ").strip()
    password = input("Password: ").strip()

    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        print("Admin login successful.")
        admin_dashboard()
    else:
        print("Invalid admin credentials.")


# delete student account
def delete_student():
    print("\n--- Delete Student Account ---")
    s_id = input("Enter Student ID to delete: ").strip()
    reason = input("Enter reason for deletion: ").strip()
    if not reason:
        print("Delete reason is required.")
        return

    t = None
    for c in students_col.find():
        if str(c["student_id"]) == s_id:
            t = c
            break

    if not t:
        print("Student ID not found.")
        return

    student_confessions = list(confessions_col.find({"student_id": t["student_id"]}))

    deleted_other_data_col.insert_one({
        "record_type": "student_account",
        "deleted_by_role": "admin",
        "deleted_by_username": ADMIN_USERNAME,
        "delete_reason": reason,
        "deleted_at": datetime.now(),
        "student_data": {
            "name": t.get("name"),
            "student_id": t.get("student_id"),
            "password": t.get("password"),
            "created_at": t.get("created_at")
        },
        "linked_confessions": [
            {
                "confession_id": str(c["_id"]),
                "confession_text": c.get("confession_text"),
                "created_at": c.get("created_at")
            }
            for c in student_confessions
        ],
        "linked_confessions_count": len(student_confessions)
    })

    students_col.delete_one({"student_id": t["student_id"]})
    confessions_col.delete_many({"student_id": t["student_id"]})
    print("Student account deleted and archived successfully.")


def admin_dashboard():
    while True:
        print_title("Admin Dashboard")
        print("1. View Total Students")
        print("2. View Total Confessions")
        print("3. Delete Student Account")
        print("4. View All Deleted Records")
        print("5. Logout")
        choice = input("Choose option: ").strip()

        if choice == "1":
            total_students = students_col.count_documents({})
            print(f"Total Students: {total_students}")
            pause()
        elif choice == "2":
            total_confessions = confessions_col.count_documents({})
            print(f"Total Confessions: {total_confessions}")
            pause()
        elif choice == "3":
            delete_student()
            pause()
        elif choice == "4":
            view_all_deleted_records()
            pause()
        elif choice == "5":
            print("Admin logout successful.")
            break
        else:
            print("Invalid choice.")


# ------------------------------
# Main menu
# ------------------------------
def main():
    while True:
        print_title("Anonymous College Confession System")
        print("1. Student Register")
        print("2. Student Login")
        print("3. Faculty Login")
        print("4. Admin Login")
        print("5. Exit")

        choice = input("Choose option: ").strip()

        if choice == "1":
            register_student()
            pause()
        elif choice == "2":
            student_login()
            pause()
        elif choice == "3":
            faculty_login()
            pause()
        elif choice == "4":
            admin_login()
            pause()
        elif choice == "5":
            print("Goodbye!")
            break
        else:
            print("Invalid option.")


if __name__ == "__main__":
    main()