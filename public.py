import flask
import datetime
import database
import os
import re
from werkzeug.utils import secure_filename
from security_utils import encrypt, decrypt   # ⭐ ADDED

public = flask.Blueprint("public", __name__)

# ------------------- Constants -------------------
DATETIME_FMT = "%Y-%m-%d %H:%M:%S"
LOCK_MINUTES = 10
MAX_FAILED = 3
SESSION_EXPIRE_MINUTES = 60
UPLOAD_DIR = "static/uploads"

os.makedirs(UPLOAD_DIR, exist_ok=True)

# ------------------- Regex Patterns -------------------
NAME_RE = re.compile(r"^[A-Za-z]{1,20}$")
EMAIL_RE = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")
PHONE_RE = re.compile(r"^\d{10}$")
USERNAME_RE = re.compile(r"^[\w.-]{3,20}$")
PWD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,16}$")

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_PHOTO_SIZE = 10 * 1024 * 1024  # 10 MB

def now_str():
    return datetime.datetime.now().strftime(DATETIME_FMT)

def parse_dt(dtstr):
    try:
        return datetime.datetime.strptime(str(dtstr), DATETIME_FMT)
    except:
        return None

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ================= INDEX =================
@public.route("/")
def index():
    return flask.render_template("index.html")

# ================= REGISTER =================
@public.route("/register", methods=["GET", "POST"])
def register():
    if flask.request.method == "GET":
        return flask.render_template("signup.html")

    form = flask.request.form
    username = form.get("username", "").strip()
    password = form.get("password", "").strip()
    fname = form.get("fname", "").strip()
    lname = form.get("lname", "").strip()
    email = form.get("email", "").strip()
    phone = form.get("phone", "").strip()
    gender = form.get("gender", "unknown")
    dob = form.get("dob", "")
    photo_file = flask.request.files.get("photo")
    user_status = "active"

    # ------------------- Basic Validations -------------------
    if not all([username, password, email, fname, lname, phone, dob, gender]):
        flask.flash("Please fill all required fields", "warning")
        return flask.redirect(flask.url_for("public.register"))

    if not NAME_RE.match(fname):
        flask.flash("Invalid first name", "danger")
        return flask.redirect(flask.url_for("public.register"))

    if not NAME_RE.match(lname):
        flask.flash("Invalid last name", "danger")
        return flask.redirect(flask.url_for("public.register"))

    if not EMAIL_RE.match(email) or len(email) > 45:
        flask.flash("Invalid email", "danger")
        return flask.redirect(flask.url_for("public.register"))

    if not PHONE_RE.match(phone):
        flask.flash("Phone must be exactly 10 digits", "danger")
        return flask.redirect(flask.url_for("public.register"))

    if gender.lower() not in ["male", "female", "rather not say"]:
        flask.flash("Invalid gender selection", "danger")
        return flask.redirect(flask.url_for("public.register"))

    if not USERNAME_RE.match(username):
        flask.flash("Username invalid (3-20 chars: letters, numbers, ., _, -)", "danger")
        return flask.redirect(flask.url_for("public.register"))

    if not PWD_RE.match(password):
        flask.flash("Password must be 8-16 chars with letters, numbers, and special char", "danger")
        return flask.redirect(flask.url_for("public.register"))

    # ------------------- Duplicate Checks -------------------
    if database.select("SELECT * FROM login WHERE username=%s", (username,)):
        flask.flash("Username already exists", "danger")
        return flask.redirect(flask.url_for("public.register"))

    if database.select("SELECT * FROM user WHERE email=%s", (email,)):
        flask.flash("Email already registered", "danger")
        return flask.redirect(flask.url_for("public.register"))

    # ------------------- Photo Upload -------------------
    photo_filename = None
    try:
        if photo_file and photo_file.filename:
            if not allowed_file(photo_file.filename):
                flask.flash("Photo must be JPG/JPEG/PNG", "danger")
                return flask.redirect(flask.url_for("public.register"))

            photo_file.stream.seek(0, os.SEEK_END)
            size = photo_file.stream.tell()
            photo_file.stream.seek(0)
            if size > MAX_PHOTO_SIZE:
                flask.flash("Photo too large (max 10 MB)", "danger")
                return flask.redirect(flask.url_for("public.register"))

            filename = secure_filename(photo_file.filename)
            uniq = str(int(datetime.datetime.utcnow().timestamp()))
            filename = f"{uniq}_{filename}"
            photo_file.save(os.path.join(UPLOAD_DIR, filename))
            photo_filename = filename
    except Exception as e:
        print(f"[ERROR] Photo handling failed: {e}")
        flask.flash(f"Photo upload failed: {e}", "danger")
        return flask.redirect(flask.url_for("public.register"))

    # ------------------- Insert into DB -------------------
    try:
        encrypted_pwd = encrypt(password)  # ⭐ ENCRYPTED

        login_id = database.insert(
            "INSERT INTO login (username,password,user_type,failed_attempts,lock_until) VALUES (%s,%s,%s,%s,%s)",
            (username, encrypted_pwd, "user", 0, None),
        )

        user_id = database.insert(
            "INSERT INTO user (login_id,fname,lname,email,phone,gender,dob,photo,user_status,date_time_reg) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (login_id, fname, lname, email, phone, gender, dob, photo_filename, user_status, now_str()),
        )

        flask.session["flash_source"] = "register_success"   # ⭐ Add this
        flask.flash("Registration successful. Please login.", "success")
        return flask.redirect(flask.url_for("public.login"))


    except Exception as e:
        print(f"[ERROR] Database insertion failed: {e}")
        flask.flash(f"Registration failed: {e}", "danger")
        return flask.redirect(flask.url_for("public.register"))

# ================= LOGIN =================
@public.route("/login", methods=["GET", "POST"])
def login():
    if flask.request.method == "GET":
        flash_source = flask.session.pop("flash_source", None)
        return flask.render_template("signin.html", flash_source=flash_source)

    username = flask.request.form.get("username", "").strip()
    password = flask.request.form.get("password", "").strip()
    ip = flask.request.remote_addr or "0.0.0.0"

    login_rows = database.select("SELECT * FROM login WHERE username=%s", (username,))
    if not login_rows:
        flask.flash("No user account with that username", "danger")
        return flask.render_template("signin.html")

    login_row = login_rows[0]
    login_id = login_row["login_id"]

    # ------------------- Check Lock -------------------
    if login_row["lock_until"]:
        lock_dt = parse_dt(login_row["lock_until"])
        if lock_dt and datetime.datetime.now() < lock_dt:
            database.insert(
                "INSERT INTO login_log (login_id, login_status, ip, date_time_login) VALUES (%s,%s,%s,%s)",
                (login_id, "locked", ip, now_str()),
            )
            flask.flash(f"Account locked until {login_row['lock_until']}", "danger")
            return flask.render_template("signin.html")
        else:
            database.update("UPDATE login SET lock_until=NULL, failed_attempts=0 WHERE login_id=%s", (login_id,))

    # ------------------- Check Blocked -------------------
    if login_row.get("status", "").lower() == "blocked":
        flask.flash("Your account is blocked.", "danger")
        return flask.render_template("signin.html")

    # ⭐ DEBUG: Print encrypted version of the entered password
    print("[DEBUG] Encrypted version of typed password:", encrypt(password))

    # ------------------- Password Check (DECRYPTED) -------------------
    stored_pwd = decrypt(login_row["password"])  # ⭐ DECRYPTED

    if password == stored_pwd:
        log_id = database.insert(
            "INSERT INTO login_log (login_id, login_status, ip, date_time_login) VALUES (%s,%s,%s,%s)",
            (login_id, "success", ip, now_str()),
        )

        database.update("UPDATE login SET failed_attempts=0, lock_until=NULL WHERE login_id=%s", (login_id,))

        created = now_str()
        session_id = database.insert(
            "INSERT INTO session (login_id, log_id, created_at, expired_at) VALUES (%s,%s,%s,%s)",
            (login_id, log_id, created, None),
        )

        database.insert(
            "INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (login_id, session_id, None, "login", f"Login from {ip}", now_str()),
        )

        flask.session["login_id"] = login_id
        flask.session["session_id"] = session_id

        usertype = login_row.get("user_type", "user").lower()

        if usertype == "admin":
            return flask.redirect(flask.url_for("admin.adminhome"))
        else:
            return flask.redirect(flask.url_for("user.userhome"))

    else:
        database.update("UPDATE login SET failed_attempts=failed_attempts+1 WHERE login_id=%s", (login_id,))
        failed_count = database.select("SELECT failed_attempts FROM login WHERE login_id=%s", (login_id,))[0]["failed_attempts"]

        database.insert(
            "INSERT INTO login_log (login_id, login_status, ip, date_time_login) VALUES (%s,%s,%s,%s)",
            (login_id, "failed", ip, now_str()),
        )

        if failed_count >= MAX_FAILED:
            lock_until = (datetime.datetime.now() + datetime.timedelta(minutes=LOCK_MINUTES)).strftime(DATETIME_FMT)
            database.update("UPDATE login SET lock_until=%s, failed_attempts=0 WHERE login_id=%s", (lock_until, login_id))
            flask.flash(f"Too many attempts. Locked until {lock_until}", "danger")
        else:
            flask.flash("Invalid username or password", "danger")

        return flask.render_template("signin.html")

# ================= LOGOUT =================
@public.route("/logout")
def logout():
    login_id = flask.session.get("login_id")
    session_id = flask.session.get("session_id")

    if login_id and session_id:
        database.update(
            "UPDATE session SET expired_at=%s WHERE login_id=%s AND session_id=%s",
            (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), login_id, session_id),
        )

        try:
            database.insert(
                "INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (login_id, session_id, None, "logout", "User logged out manually", now_str()),
            )
        except Exception as e:
            print("[ERROR] Failed to log logout activity:", e)

    flask.session.pop("login_id", None)
    flask.session.pop("session_id", None)
    return flask.redirect(flask.url_for("public.index"))

# ================= AUTO LOGOUT =================
@public.route("/auto_logout", methods=["POST"])
def auto_logout():
    login_id = flask.session.get("login_id")
    session_id = flask.session.get("session_id")

    if login_id and session_id:
        try:
            database.update(
                "UPDATE session SET expired_at=%s WHERE login_id=%s AND session_id=%s",
                (now_str(), login_id, session_id),
            )

            database.insert(
                "INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (login_id, session_id, None, "auto_logout", "User auto logged out", now_str()),
            )
        except Exception as e:
            print("[ERROR] auto_logout failed:", e)

    flask.session.pop("login_id", None)
    flask.session.pop("session_id", None)
    return "", 204
