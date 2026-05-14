from flask import Blueprint, render_template, session, redirect, url_for, flash, request, jsonify
from datetime import datetime
from werkzeug.utils import secure_filename
from flask_socketio import emit
from socket_instance import socketio  # ✅ Correct import (no circular)
from database import select, insert, update
import os, re
from security_utils import encrypt, decrypt


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# ---------------------------
# 🏠 Admin Dashboard
# ---------------------------
@admin_bp.route("/home")
def adminhome():
    """Admin dashboard — shows statistics and recent honeypot logins."""
    
    # ✅ Restrict access to admins only
    if "session_id" not in session:
        flash("Please log in first", "warning")
        return redirect(url_for("public.login"))

    # 📊 USER STATS (single efficient query)
    stats = select("""
        SELECT 
            COUNT(*) AS total_users,
            SUM(CASE WHEN user_type='honeypot' THEN 1 ELSE 0 END) AS honeypot_count,
            SUM(CASE WHEN user_type='user' THEN 1 ELSE 0 END) AS genuine_count
        FROM login
        WHERE user_type IN ('user', 'honeypot')
    """)[0] if select else {"total_users": 0, "honeypot_count": 0, "genuine_count": 0}

    total_users = stats.get("total_users", 0) or 0
    honeypot_count = stats.get("honeypot_count", 0) or 0
    genuine_count = stats.get("genuine_count", 0) or 0

    # 💬 FEEDBACK STATS
    feedback_stats = select("""
        SELECT 
            COUNT(*) AS total_feedback,
            SUM(CASE WHEN reply IS NOT NULL AND reply <> '' THEN 1 ELSE 0 END) AS replied,
            SUM(CASE WHEN reply IS NULL OR reply = '' THEN 1 ELSE 0 END) AS not_replied
        FROM complaint
    """)[0] if select else {"total_feedback": 0, "replied": 0, "not_replied": 0}

    total_feedback = feedback_stats.get("total_feedback", 0) or 0
    replied = feedback_stats.get("replied", 0) or 0
    not_replied = feedback_stats.get("not_replied", 0) or 0

    # 🕵️‍♂️ RECENT HONEYPOT LOGINS (JOIN user + login)
    recent_logins = select("""
        SELECT 
            ua.date_time_activity, 
            ua.details,
            l.username,
            u.fname, 
            u.lname
        FROM user_activity ua
        JOIN login l ON ua.login_id = l.login_id
        JOIN user u ON u.login_id = l.login_id
        WHERE ua.activity_type = 'login' 
          AND l.user_type = 'honeypot'
        ORDER BY ua.date_time_activity DESC
        LIMIT 5
    """)

    return render_template(
        "adminhome.html",
        total_users=total_users,
        honeypot_count=honeypot_count,
        genuine_count=genuine_count,
        total_feedback=total_feedback,
        replied=replied,
        not_replied=not_replied,
        recent_logins=recent_logins
    )

# ------------------- Config -------------------
UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ------------------- Regex Patterns -------------------
NAME_RE = re.compile(r"^[A-Za-z]{1,20}$")  # First/Last name letters max 20
EMAIL_RE = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")  # Basic email
PHONE_RE = re.compile(r"^\d{10}$")  # Exactly 10 digits
USERNAME_RE = re.compile(r"^[\w.-]{3,20}$")  # Username 3-20 chars letters, numbers, ., _, -
PWD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,16}$")  # Password 8-16 chars
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_PHOTO_SIZE = 10 * 1024 * 1024  # 10 MB


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def now_str():
    """Return current datetime string in standard DB format."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

@admin_bp.route("/adminadd_honeypot", methods=["GET"])
def adminadd_honeypot():
    # Only admins can access
    if "session_id" not in session:
        flash("Please log in first", "warning")
        return redirect(url_for("public.login"))
    
    return render_template("adminadd_honeypots.html")

# ==========================================================
# 🔹 ADMIN ADD HONEYPOT USER
# ==========================================================
@admin_bp.route("/add_honeypot", methods=["GET", "POST"])
def add_honeypot():
    """Admin adds a honeypot (fake) user."""
    if "session_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("public.login"))

    if request.method == "GET":
        users = select("""
            SELECT u.*, l.username 
            FROM user u 
            JOIN login l ON u.login_id = l.login_id
            WHERE l.user_type = 'honeypot'
            ORDER BY u.date_time_reg DESC
        """)
        return render_template("adminview_honeypots.html", users=users)

    # ------------------- Get Form Data -------------------
    form = request.form
    fname = form.get("fname", "").strip()
    lname = form.get("lname", "").strip()
    username = form.get("username", "").strip()
    password = form.get("password", "").strip()
    email = form.get("email", "").strip()
    phone = form.get("phone", "").strip()
    gender = form.get("gender", "").strip()
    dob = form.get("dob", "").strip()
    photo_file = request.files.get("photo")
    user_status = "active"

    # ------------------- Validation -------------------
    if not all([fname, lname, username, password, email, phone, gender, dob]):
        flash("Please fill all fields.", "warning")
        return redirect(url_for("admin.add_honeypot"))

    if not NAME_RE.match(fname):
        flash("Invalid first name.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    if not NAME_RE.match(lname):
        flash("Invalid last name.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    if not EMAIL_RE.match(email):
        flash("Invalid email format.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    if not PHONE_RE.match(phone):
        flash("Phone number must be 10 digits.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    if gender.lower() not in ["male", "female", "rather not say"]:
        flash("Invalid gender option.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    if not USERNAME_RE.match(username):
        flash("Invalid username format.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    if not PWD_RE.match(password):
        flash("Password must be 8–16 chars, include letters, numbers & symbols.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    # ------------------- Duplicate Checks -------------------
    if select("SELECT * FROM login WHERE username=%s", (username,)):
        flash("Username already exists.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    if select("SELECT * FROM user WHERE email=%s", (email,)):
        flash("Email already registered.", "danger")
        return redirect(url_for("admin.add_honeypot"))

    # ------------------- Handle Photo Upload -------------------
    photo_filename = None
    try:
        if photo_file and photo_file.filename:
            if not allowed_file(photo_file.filename):
                flash("Photo must be JPG, JPEG, or PNG.", "danger")
                return redirect(url_for("admin.add_honeypot"))

            photo_file.stream.seek(0, os.SEEK_END)
            size = photo_file.stream.tell()
            photo_file.stream.seek(0)
            if size > MAX_PHOTO_SIZE:
                flash("Photo too large (max 10 MB).", "danger")
                return redirect(url_for("admin.add_honeypot"))

            filename = secure_filename(photo_file.filename)
            uniq = str(int(datetime.utcnow().timestamp()))
            filename = f"{uniq}_{filename}"
            photo_file.save(os.path.join(UPLOAD_DIR, filename))
            photo_filename = filename
    except Exception as e:
        flash(f"Photo upload failed: {e}", "danger")
        return redirect(url_for("admin.add_honeypot"))

    # ------------------- Database Insertion -------------------
    try:
        # ⭐ ENCRYPT honeypot password before saving
        encrypted_pwd = encrypt(password)

        # Insert login
        login_id = insert("""
            INSERT INTO login (username, password, user_type, failed_attempts, lock_until)
            VALUES (%s, %s, 'honeypot', 0, NULL)
        """, (username, encrypted_pwd))

        # Insert into cred table (count = 0)
        insert("INSERT INTO cred (login_id, count) VALUES (%s, %s)", (login_id, 0))

        # Insert into user table
        insert("""
            INSERT INTO user (login_id, fname, lname, email, phone, gender, dob, photo, user_status, date_time_reg)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (login_id, fname, lname, email, phone, gender, dob, photo_filename, user_status, now_str()))

        flash("✅ Honeypot user added successfully!", "success")
        return redirect(url_for("admin.honeypot_accounts"))


    except Exception as e:
        flash(f"Error creating honeypot: {e}", "danger")
        print("[ERROR]", e)
        return redirect(url_for("admin.add_honeypot"))




# ---------------------------
# 🐝 View Honeypot Accounts
# ---------------------------
@admin_bp.route("/honeypot_accounts")
def honeypot_accounts():
    if "session_id" not in session:
        flash("Please log in first", "warning")
        return redirect(url_for("public.login"))

    users = select("""
        SELECT u.*, l.username, l.password, l.user_type, l.login_id
        FROM user u
        JOIN login l ON u.login_id = l.login_id
        WHERE l.user_type = 'honeypot'
        ORDER BY u.date_time_reg DESC
    """)

    # 🔥 Decrypt passwords before sending to template
    for u in users:
        try:
            dec = decrypt(u["password"])
            u["decrypted_password"] = dec

            # ⭐ DEBUG PRINT — shows login_id + decrypted password
            print(f"[DEBUG] Honeypot User {u['login_id']} password → {dec}")

        except Exception as e:
            print(f"[ERROR decrypting password for login_id {u['login_id']}]: {e}")
            u["decrypted_password"] = "[decrypt error]"

    return render_template("adminview_honeypots.html", users=users)





# ---------------------------
# 👥 View Valid (Genuine) Users
# ---------------------------
# ==================== VALID USERS PAGE ==================== #
@admin_bp.route("/valid_users")
def adminview_users():
    if "session_id" not in session:
        flash("Please log in first", "warning")
        return redirect(url_for("public.login"))

    # ✅ Fetch all genuine (non-honeypot) users
    users = select("""
        SELECT u.*, l.username
        FROM user u
        JOIN login l ON u.login_id = l.login_id
        WHERE l.user_type='user'
        ORDER BY u.date_time_reg DESC
    """)
    return render_template("adminview_users.html", users=users)


# ==================== BLOCK / UNBLOCK USER ==================== #
# ==================== BLOCK USER ==================== #
@admin_bp.route("/block_user/<int:login_id>")
def block_user(login_id):
    # Get user_type from login table
    row = select("SELECT user_type FROM login WHERE login_id=%s", (login_id,))
    user_type = row[0]["user_type"] if row else "user"

    # Update status
    update("UPDATE user SET user_status='blocked' WHERE login_id=%s", (login_id,))
    flash("User blocked successfully!", "warning")

    # Redirect based on user_type
    if user_type == "honeypot":
        return redirect(url_for("admin.honeypot_accounts"))
    elif user_type == "user":
        return redirect(url_for("admin.adminview_users"))
    else:
        return redirect(url_for("admin.adminhome"))


# ==================== UNBLOCK USER ==================== #
@admin_bp.route("/unblock_user/<int:login_id>")
def unblock_user(login_id):
    # Get user_type from login table
    row = select("SELECT user_type FROM login WHERE login_id=%s", (login_id,))
    user_type = row[0]["user_type"] if row else "user"

    # Update status
    update("UPDATE user SET user_status='active' WHERE login_id=%s", (login_id,))
    flash("User unblocked successfully!", "success")

    # Redirect based on user_type
    if user_type == "honeypot":
        return redirect(url_for("admin.honeypot_accounts"))
    elif user_type == "user":
        return redirect(url_for("admin.adminview_users"))
    else:
        return redirect(url_for("admin.adminhome"))


# ==================== DELETE USER ==================== #
@admin_bp.route("/delete_user/<int:login_id>")
def delete_user(login_id):

    print("\n==============================")
    print(">>> DELETE USER REQUESTED:", login_id)
    print("==============================\n")

    try:
        # -------------------------
        # 1️⃣ Fetch user type first
        # -------------------------
        row = select("SELECT user_type FROM login WHERE login_id=%s", (login_id,))
        print("Step 1: User type row =", row)

        user_type = row[0]["user_type"] if row else "user"
        print("Detected user_type =", user_type)

        # -------------------------
        # 2️⃣ Delete likes on user's posts
        # -------------------------
        posts = select("SELECT post_id FROM post WHERE login_id=%s", (login_id,))
        print("Step 2: Posts owned by user =", posts)

        post_ids = [p["post_id"] for p in posts]
        print("Post IDs =", post_ids)

        if post_ids:
            for pid in post_ids:
                print(f"Deleting likes for post_id={pid}")
                update("DELETE FROM `like` WHERE post_id=%s", (pid,))

        # -------------------------
        # 3️⃣ Delete related data from other tables
        # -------------------------
        tables = [
            ("chat", "sender_id=%s OR receiver_id=%s"),
            ("comment", "login_id=%s OR parent_comment_id=%s"),
            ("complaint", "login_id=%s"),
            ("friend_request", "from_id=%s OR to_id=%s"),
            ("post", "login_id=%s"),
            ("`like`", "login_id=%s"),
            ("login_log", "login_id=%s"),
            ("session", "login_id=%s"),
            ("user_activity", "login_id=%s"),
            ("cred", "login_id=%s"),   # ⭐ VERY IMPORTANT – added
        ]

        print("\nStep 3: Deleting from dependent tables:\n")

        for table, condition in tables:
            placeholder_count = condition.count("%s")
            params = tuple([login_id] * placeholder_count)

            print(f"⮞ Deleting from {table} WHERE {condition} | params = {params}")

            try:
                update(f"DELETE FROM {table} WHERE {condition}", params)
            except Exception as e:
                print(f"❌ ERROR deleting from {table}:", e)

        # -------------------------
        # 4️⃣ Delete user row
        # -------------------------
        print("\nStep 4: Deleting from user table")

        try:
            result = update("DELETE FROM user WHERE login_id=%s", (login_id,))
            print("User delete result =", result)
        except Exception as e:
            print("❌ ERROR deleting from user:", e)

        # -------------------------
        # 5️⃣ Delete login row
        # -------------------------
        print("\nStep 5: Deleting from login table")

        try:
            result = update("DELETE FROM login WHERE login_id=%s", (login_id,))
            print("Login delete result =", result)
        except Exception as e:
            print("❌ ERROR deleting from login:", e)

        flash("User and related data deleted successfully!", "success")
        print("\n>>> DELETE COMPLETED SUCCESSFULLY\n")

    except Exception as e:
        print("❌ FATAL DELETE ERROR:", e)
        flash(f"Error deleting user: {e}", "danger")

    # -------------------------
    # Redirect based on type
    # -------------------------
    if user_type == "honeypot":
        return redirect(url_for("admin.honeypot_accounts"))
    elif user_type == "user":
        return redirect(url_for("admin.adminview_users"))
    else:
        return redirect(url_for("admin.adminhome"))



# ---------------------------
# 💬 Feedback Management
# ---------------------------
@admin_bp.route("/feedback", methods=["GET", "POST"])
def adminfeedback():
    # ✅ Ensure only logged-in admins can access
    if "session_id" not in session:
        flash("Please log in first", "warning")
        return redirect(url_for("public.login"))

    # ✅ Handle reply submission
    if request.method == "POST":
        cid = request.form.get("cid")
        reply = request.form.get("reply", "").strip()

        if not cid or not reply:
            flash("Reply cannot be empty.", "danger")
        else:
            # Update reply in the complaint table
            update("UPDATE complaint SET reply=%s WHERE complaint_id=%s", (reply, cid))
            flash("Reply sent successfully!", "success")

        return redirect(url_for("admin.adminfeedback"))

    # ✅ Fetch feedbacks to display
    feedbacks = select("""
        SELECT c.complaint_id, c.complaint, c.reply, l.username, c.date_time_complaint
        FROM complaint c
        JOIN login l ON c.login_id = l.login_id
        ORDER BY c.date_time_complaint DESC
    """)

    return render_template("adminfeedback.html", feedbacks=feedbacks)
# ==========================================================
# 🧾 GENERATE PDF REPORT FOR A HONEYPOT USER (HIGH QUALITY)
# ==========================================================
from flask import send_file, flash, redirect, url_for, session
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from io import BytesIO


# ✅ Headless backend for Flask
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from database import select

@admin_bp.route("/generate_report/<int:login_id>")
def generate_report(login_id):
    """Generate a high-quality, structured PDF activity report for a honeypot user."""

    # ✅ Restrict to admin
    if "session_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("public.login"))

    # ✅ Get honeypot info
    user_info = select("SELECT username, user_type FROM login WHERE login_id=%s", (login_id,))
    if not user_info:
        flash("User not found.", "danger")
        return redirect(url_for("admin.honeypot_accounts"))

    username = user_info[0]["username"]
    user_type = user_info[0]["user_type"]
    if user_type != "honeypot":
        flash("Report generation allowed only for honeypot users.", "danger")
        return redirect(url_for("admin.honeypot_accounts"))

    # ✅ Get all activities
    activities = select("""
        SELECT ua.session_id, ua.activity_type, ua.details, ua.date_time_activity, 
               s.created_at AS session_start, s.expired_at AS session_end
        FROM user_activity ua
        JOIN session s ON ua.session_id = s.session_id
        WHERE ua.login_id = %s
        ORDER BY ua.session_id, ua.date_time_activity
    """, (login_id,))

    if not activities:
        flash("No activities found for this user.", "info")
        return redirect(url_for("admin.honeypot_accounts"))

    # ✅ Group by session
    sessions = {}
    for a in activities:
        sid = a["session_id"]
        sessions.setdefault(sid, {"info": a, "activities": []})
        sessions[sid]["activities"].append(a)

    # ✅ PDF setup
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=50, rightMargin=50, topMargin=50, bottomMargin=50)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('title_style', parent=styles['Title'], alignment=TA_CENTER, fontSize=20, spaceAfter=10)
    heading_style = ParagraphStyle('heading_style', parent=styles['Heading2'], spaceAfter=8, fontSize=14)
    normal_style = ParagraphStyle('normal_style', parent=styles['Normal'], spaceAfter=4, leading=14)
    story = []

    # 🧩 Header
    story.append(Paragraph(f"Honeypot Activity Report: <b>{username}</b>", title_style))
    story.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
    story.append(Spacer(1, 20))

    overall_activity = {}

    # ======================================================
    # 🔹 EACH SESSION
    # ======================================================
    for sid, data in sessions.items():
        info = data["info"]
        acts = data["activities"]

        story.append(Paragraph(f"<b>Session ID:</b> {sid}", heading_style))
        story.append(Paragraph(
            f"Start: {info['session_start']} &nbsp;&nbsp;&nbsp; End: {info['session_end'] or 'Active / Not Closed'}",
            normal_style
        ))
        story.append(Spacer(1, 10))

        # 🔸 Activities list
        for act in acts:
            story.append(Paragraph(
                f"<b>{act['date_time_activity']}</b> — <b>{act['activity_type']}</b>: {act['details']}",
                normal_style
            ))
            overall_activity[act["activity_type"]] = overall_activity.get(act["activity_type"], 0) + 1

        story.append(Spacer(1, 14))

        # 🔸 Pie chart (in-memory, high resolution)
        session_counts = {}
        for act in acts:
            session_counts[act["activity_type"]] = session_counts.get(act["activity_type"], 0) + 1

        if session_counts:
            fig, ax = plt.subplots(figsize=(5.5, 5.5), dpi=150)  # ✅ Larger & sharper
            wedges, texts, autotexts = ax.pie(
                session_counts.values(),
                labels=session_counts.keys(),
                autopct="%1.1f%%",
                startangle=90,
                textprops={'fontsize': 9}
            )
            ax.axis("equal")  # ✅ Perfect circle
            plt.tight_layout()
            ax.set_title(f"Session {sid} Activity Distribution", fontsize=12, pad=15)

            img_buf = BytesIO()
            plt.savefig(img_buf, format="png", bbox_inches='tight')
            plt.close(fig)
            img_buf.seek(0)

            story.append(Image(img_buf, width=420, height=300))  # ✅ Perfectly sized and centered
            story.append(Spacer(1, 25))

    # ======================================================
    # 🔹 OVERALL SUMMARY
    # ======================================================
    if overall_activity:
        fig, ax = plt.subplots(figsize=(5.5, 5.5), dpi=150)
        wedges, texts, autotexts = ax.pie(
            overall_activity.values(),
            labels=overall_activity.keys(),
            autopct="%1.1f%%",
            startangle=90,
            textprops={'fontsize': 9}
        )
        ax.axis("equal")
        plt.tight_layout()
        ax.set_title(f"Overall Activity Distribution for {username}", fontsize=12, pad=15)

        img_buf = BytesIO()
        plt.savefig(img_buf, format="png", bbox_inches='tight')
        plt.close(fig)
        img_buf.seek(0)

        story.append(Paragraph("<b>Overall Activity Summary</b>", heading_style))
        story.append(Image(img_buf, width=420, height=300))
        story.append(Spacer(1, 25))

    # ======================================================
    # ✅ BUILD PDF
    # ======================================================
    doc.build(story)
    buffer.seek(0)
    filename = f"{username}_activity_report.pdf"

    return send_file(buffer, as_attachment=True, download_name=filename, mimetype="application/pdf")
