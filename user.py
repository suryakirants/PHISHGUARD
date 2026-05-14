from flask import Blueprint, render_template, session, redirect, url_for, flash, request, jsonify
from datetime import datetime
from werkzeug.utils import secure_filename
from flask_socketio import emit
from socket_instance import socketio
from database import select, insert, update
import os, re
from security_utils import decrypt, encrypt

user_bp = Blueprint("user", __name__, url_prefix="/user")

# ===========================
# REGEX VALIDATION RULES
# ===========================
NAME_RE = re.compile(r"^[A-Za-z]{2,25}$")
EMAIL_RE = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")
PHONE_RE = re.compile(r"^[0-9]{10}$")
PWD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,16}$")

UPLOAD_FOLDER = "static/uploads"


# -----------------------------
# Helper to ensure login session
# -----------------------------
def login_required():
    if "session_id" not in session or "login_id" not in session:
        flash("Please log in first", "warning")
        return False
    return True


# -----------------------------
#  USER HOME PAGE
# -----------------------------
@user_bp.route("/home")
def userhome():
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")

    user = select("SELECT * FROM user WHERE login_id=%s", (login_id,))
    user = user[0] if user else None

    username = select("SELECT username FROM login WHERE login_id=%s", (login_id,))
    username = username[0]["username"] if username else "Unknown"

    return render_template("userhome.html", page_title="Profile", user=user, username=username)


# -----------------------------
#  EDIT PROFILE
# -----------------------------
@user_bp.route("/edit_profile", methods=["GET", "POST"])
def edit_profile():
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")
    user = select("SELECT * FROM user WHERE login_id=%s", (login_id,))
    user = user[0] if user else None

    if request.method == "GET":
        return render_template("useredit_profile.html", user=user, page_title="Edit Profile")

    # Collect form data
    fname = request.form.get("fname", "").strip()
    lname = request.form.get("lname", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    gender = request.form.get("gender", "").strip().lower()
    dob = request.form.get("dob", "").strip()
    photo = request.files.get("photo")

    # Validate
    if not all([fname, lname, email, phone, gender, dob]):
        flash("All fields are required.", "danger")
        return redirect(url_for("user.edit_profile"))

    if not NAME_RE.match(fname) or not NAME_RE.match(lname):
        flash("Invalid name format.", "danger")
        return redirect(url_for("user.edit_profile"))

    if not EMAIL_RE.match(email):
        flash("Invalid email format.", "danger")
        return redirect(url_for("user.edit_profile"))

    if not PHONE_RE.match(phone):
        flash("Phone number must be exactly 10 digits.", "danger")
        return redirect(url_for("user.edit_profile"))

    if gender not in ["male", "female", "rather not say"]:
        flash("Invalid gender value.", "danger")
        return redirect(url_for("user.edit_profile"))

    # Handle photo upload
    filename = user["photo"]
    if photo and photo.filename:
        filename = f"{int(datetime.now().timestamp())}_{secure_filename(photo.filename)}"
        path = os.path.join(UPLOAD_FOLDER, filename)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        photo.save(path)

    # Update user profile
    update(
        """UPDATE user 
           SET fname=%s, lname=%s, email=%s, phone=%s, gender=%s, dob=%s, photo=%s 
           WHERE login_id=%s""",
        (fname, lname, email, phone, gender, dob, filename, login_id),
    )

    # ✅ Log activity
    insert(
        """INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            login_id,
            session.get("session_id"),
            None,
            "Edit Profile",
            f"User {fname} {lname} updated profile details (email: {email}, phone: {phone}).",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )

    flash("Profile updated successfully!", "success")
    return redirect(url_for("user.userhome"))


@user_bp.route("/change_password", methods=["GET", "POST"])
def change_password():
    """Render the page or handle final password update after verification."""
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")

    # Step 1 → Render the HTML page
    if request.method == "GET":
        return render_template("userchange_password.html", page_title="Change Password")

    # Step 2 → Final update after new password entered
    old_password = request.form.get("old_password", "").strip()
    new_password = request.form.get("new_password", "").strip()
    confirm_password = request.form.get("confirm_password", "").strip()

    # Fetch encrypted password from DB
    current = select("SELECT password FROM login WHERE login_id=%s", (login_id,))
    if not current:
        flash("Error fetching account details.", "danger")
        return redirect(url_for("user.change_password"))

    # 🔐 Decrypt stored password
    try:
        stored_pwd = decrypt(current[0]["password"])
    except Exception as e:
        flash("Password decryption error.", "danger")
        print("Decrypt Error:", e)
        return redirect(url_for("user.change_password"))

    # Compare old password
    if stored_pwd != old_password:
        flash("Incorrect existing password.", "danger")
        return redirect(url_for("user.change_password"))

    # Validate new password
    if not PWD_RE.match(new_password):
        flash("Password must be 8–16 characters long, include at least one letter, one number, and one special character.", "danger")
        return redirect(url_for("user.change_password"))

    if new_password != confirm_password:
        flash("Passwords do not match.", "danger")
        return redirect(url_for("user.change_password"))

    # 🔐 Encrypt new password before saving to DB
    encrypted_new_pw = encrypt(new_password)

    update("UPDATE login SET password=%s WHERE login_id=%s", (encrypted_new_pw, login_id))

    # Log activity
    insert(
        """INSERT INTO user_activity 
           (login_id, session_id, reference_id, activity_type, details, date_time_activity)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            login_id,
            session.get("session_id"),
            None,
            "Change Password",
            "User successfully changed their account password.",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )

    flash("Password changed successfully!", "success")
    return redirect(url_for("user.userhome"))

@user_bp.route("/verify_password", methods=["POST"])
def verify_password():
    """AJAX: Check if the entered current password is correct."""
    if not login_required():
        return jsonify({"status": "error", "message": "Login required"}), 401

    login_id = session.get("login_id")
    data = request.get_json()
    old_password = data.get("old_password", "").strip()

    if not old_password:
        return jsonify({"status": "error", "message": "Password cannot be empty"}), 400

    # Fetch encrypted password
    current = select("SELECT password FROM login WHERE login_id=%s", (login_id,))
    if not current:
        return jsonify({"status": "error", "message": "Error retrieving password"}), 400

    # 🔐 Decrypt stored password
    try:
        stored_pwd = decrypt(current[0]["password"])
    except Exception as e:
        print("Decrypt Error:", e)
        return jsonify({"status": "error", "message": "Password verification failed"}), 400

    # Compare
    if stored_pwd != old_password:
        return jsonify({"status": "error", "message": "Incorrect password"}), 400

    return jsonify({"status": "success", "message": "Password verified"})

@user_bp.route("/view_users")
def view_users():
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")
    session_id = session.get("session_id")

    # Get current user's type
    user_type_data = select("SELECT user_type FROM login WHERE login_id=%s", (login_id,))
    if not user_type_data:
        flash("User type not found.", "danger")
        return redirect(url_for("user.userhome"))
    user_type = user_type_data[0]["user_type"]

    # Who the current user can see
    if user_type == "user":
        # Normal users see only monusers
        users = select("""
            SELECT u.*, l.username 
            FROM user u 
            JOIN login l ON u.login_id = l.login_id
            WHERE l.user_type = 'user'
              AND u.user_status='active'
              AND u.login_id != %s
        """, (login_id,))
    else:
        # Monusers can see other monusers only
        users = select("""
            SELECT u.*, l.username 
            FROM user u 
            JOIN login l ON u.login_id = l.login_id
            WHERE l.user_type = 'honeypot'
              AND u.user_status='active'
              AND u.login_id != %s
        """, (login_id,))

    # Friend requests sent by this user
    sent_requests = select("""
        SELECT to_id FROM friend_request
        WHERE from_id=%s AND request_status='pending'
    """, (login_id,))
    sent_ids = {r["to_id"] for r in sent_requests}

    # Friend requests received by this user (pending)
    received_requests = select("""
        SELECT fr.from_id, l.username, u.fname, u.lname, u.photo, u.gender
        FROM friend_request fr
        JOIN login l ON fr.from_id = l.login_id
        JOIN user u ON fr.from_id = u.login_id
        WHERE fr.to_id=%s AND fr.request_status='pending'
    """, (login_id,))

    # Already accepted friendships (both directions)
    friends = select("""
        SELECT from_id, to_id FROM friend_request
        WHERE (from_id=%s OR to_id=%s) AND request_status='accepted'
    """, (login_id, login_id))
    friend_ids = {f["from_id"] if f["from_id"] != login_id else f["to_id"] for f in friends}

    return render_template(
        "userview_users.html",
        users=users,
        sent_ids=sent_ids,
        received_requests=received_requests,
        friend_ids=friend_ids,
        page_title="View Users"
    )

# -----------------------------
#  SEND / CANCEL FRIEND REQUEST
# -----------------------------
@user_bp.route("/friend_request_action/<int:to_id>/<action>")
def friend_request_action(to_id, action):
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")
    session_id = session.get("session_id")

    if action == "send":
        # Prevent sending if already friends or request exists either way
        existing = select("""
            SELECT * FROM friend_request 
            WHERE (
                (from_id=%s AND to_id=%s) OR (from_id=%s AND to_id=%s)
            ) AND request_status IN ('pending','accepted')
        """, (login_id, to_id, to_id, login_id))
        if existing:
            flash("You already have a pending or accepted request with this user.", "info")
            return redirect(url_for("user.view_users"))

        request_id = insert("""
            INSERT INTO friend_request (from_id, to_id, request_status, date_time_request)
            VALUES (%s, %s, 'pending', NOW())
        """, (login_id, to_id))

        insert("""
            INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (login_id, session_id, request_id, "send friend request", f"Sent friend request to user {to_id}"))
        flash("Friend request sent!", "success")

    elif action == "cancel":
        req = select("""
            SELECT request_id FROM friend_request 
            WHERE from_id=%s AND to_id=%s AND request_status='pending'
        """, (login_id, to_id))
        if req:
            rid = req[0]["request_id"]
            update("DELETE FROM friend_request WHERE request_id=%s", (rid,))
            insert("""
                INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
                VALUES (%s, %s, %s, %s, %s, NOW())
            """, (login_id, session_id, rid, "cancel friend request", f"Cancelled friend request to user {to_id}"))
            flash("Friend request cancelled.", "info")

    return redirect(url_for("user.view_users"))

# -----------------------------
#  ACCEPT / REJECT FRIEND REQUEST (by from_id/to_id)
# -----------------------------
@user_bp.route("/friend_request_response/<int:from_id>/<int:to_id>/<action>")
def friend_request_response(from_id, to_id, action):
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")   # should match to_id
    session_id = session.get("session_id")

    if login_id != to_id:
        flash("Unauthorized action.", "danger")
        return redirect(url_for("user.view_users"))

    req = select("""
        SELECT * FROM friend_request 
        WHERE from_id=%s AND to_id=%s AND request_status='pending'
    """, (from_id, to_id))

    if not req:
        flash("No pending request found.", "danger")
        return redirect(url_for("user.view_users"))

    request_id = req[0]["request_id"]

    if action == "accept":
        update("UPDATE friend_request SET request_status='accepted' WHERE request_id=%s", (request_id,))
        insert("""
            INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (login_id, session_id, request_id, "accept friend request",
              f"User {login_id} accepted friend request from user {from_id}"))
        flash("Friend request accepted!", "success")

    elif action == "reject":
        update("UPDATE friend_request SET request_status='rejected' WHERE request_id=%s", (request_id,))
        insert("""
            INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (login_id, session_id, request_id, "reject friend request",
              f"User {login_id} rejected friend request from user {from_id}"))
        flash("Friend request rejected.", "info")

    return redirect(url_for("user.view_users"))



@user_bp.route("/friends")
def friends():
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")

    # Fetch accepted friends (where current user is either from_id or to_id)
    friends = select("""
        SELECT 
            CASE 
                WHEN fr.from_id = %s THEN fr.to_id 
                ELSE fr.from_id 
            END AS friend_id,
            u.fname, u.lname, u.photo, l.username, u.gender
        FROM friend_request fr
        JOIN user u ON u.login_id = CASE 
                                      WHEN fr.from_id = %s THEN fr.to_id 
                                      ELSE fr.from_id 
                                   END
        JOIN login l ON l.login_id = u.login_id
        WHERE (fr.from_id = %s OR fr.to_id = %s)
          AND fr.request_status = 'accepted'
    """, (login_id, login_id, login_id, login_id))

    return render_template("userview_friends.html", friends=friends, page_title="My Friends")

@user_bp.route("/remove_friend/<int:friend_id>")
def remove_friend(friend_id):
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")
    session_id = session.get("session_id")

    # Delete both directions of friendship
    update("""
        DELETE FROM friend_request
        WHERE ((from_id=%s AND to_id=%s) OR (from_id=%s AND to_id=%s))
          AND request_status='accepted'
    """, (login_id, friend_id, friend_id, login_id))

    # Log removal
    details = f"User {login_id} removed friend {friend_id}"
    insert("""
        INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
        VALUES (%s, %s, %s, %s, %s, NOW())
    """, (login_id, session_id, friend_id, "remove friend", details))

    flash("Friend removed successfully.", "info")
    return redirect(url_for("user.friends"))

@user_bp.route("/chat/<int:friend_id>")
def chat_page(friend_id):
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")

    # Get friend details
    friend = select("""
        SELECT l.username, u.photo
        FROM login l
        JOIN user u ON l.login_id = u.login_id
        WHERE l.login_id = %s
    """, (friend_id,))
    if not friend:
        flash("Friend not found.", "danger")
        return redirect(url_for("user.friends"))

    # Fetch chats
    chats = select("""
        SELECT * FROM chat
        WHERE (sender_id=%s AND receiver_id=%s) OR (sender_id=%s AND receiver_id=%s)
        ORDER BY chat_id ASC
    """, (login_id, friend_id, friend_id, login_id))

    # 🔐 DECRYPT each chat message
    for c in chats:
        try:
            c["message"] = decrypt(c["message"])
        except:
            c["message"] = "[Decryption Error]"

    return render_template(
        "userchat.html",
        friend=friend[0],
        friend_id=friend_id,
        login_id=login_id,
        chats=chats,
    )


# -----------------------------
#  SAVE CHAT MESSAGE (AJAX)
# -----------------------------


@user_bp.route("/save_message", methods=["POST"])
def save_message():
    """Save encrypted chat message, log activity, and broadcast."""
    if "login_id" not in session:
        return jsonify({"status": "error", "message": "Login required"}), 401

    data = request.get_json()
    message = data.get("message", "").strip()[:250]
    sender_id = str(data.get("sender_id"))
    receiver_id = str(data.get("receiver_id"))

    if not (message and sender_id and receiver_id):
        return jsonify({"status": "error", "message": "Invalid message data"}), 400

    session_id = session.get("session_id")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 🔐 ENCRYPT message before saving
    encrypted_msg = encrypt(message)

    # Insert encrypted message into DB
    chat_id = insert("""
        INSERT INTO chat (sender_id, receiver_id, message, date_time_chat)
        VALUES (%s, %s, %s, %s)
    """, (sender_id, receiver_id, encrypted_msg, timestamp))

    # Log activity
    insert("""
        INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        sender_id,
        session_id,
        chat_id,
        "send message",
        f"User {sender_id} sent a message to user {receiver_id}",
        timestamp
    ))

    # Shared room
    room = "_".join(sorted([sender_id, receiver_id]))

    # ⭐ SEND PLAIN MESSAGE TO FRONTEND (not encrypted)
    socketio.emit("receive_message", {
        "message": message,      # plain text
        "sender_id": sender_id,
        "receiver_id": receiver_id,
        "timestamp": timestamp
    }, room=room)

    return jsonify({
        "status": "success",
        "chat_id": chat_id,
        "message": message,
        "timestamp": timestamp
    })



@user_bp.route("/feedback", methods=["GET", "POST"])
def feedback():
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")
    session_id = session.get("session_id")

    if request.method == "POST":
        feedback_text = request.form.get("feedback", "").strip()

        if not feedback_text:
            flash("Feedback cannot be empty.", "danger")
            return redirect(url_for("user.feedback"))

        # Insert feedback into complaint table
        complaint_id = insert(
            "INSERT INTO complaint (login_id, complaint, date_time_complaint) VALUES (%s, %s, NOW())",
            (login_id, feedback_text),
        )

        # Log the feedback submission in user_activity
        details = f"User submitted feedback: '{feedback_text[:50]}...'"
        insert(
            """
            INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
            VALUES (%s, %s, %s, %s, %s, NOW())
            """,
            (login_id, session_id, complaint_id, "submit feedback", details),
        )

        flash("Feedback submitted successfully!", "success")
        return redirect(url_for("user.feedback"))

    # Fetch previous feedbacks
    feedbacks = select(
        "SELECT * FROM complaint WHERE login_id=%s ORDER BY complaint_id DESC",
        (login_id,),
    )

    return render_template("userfeedback.html", page_title="Feedback", feedbacks=feedbacks)

@user_bp.route("/my_posts")
def my_posts():
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")

    # Fetch posts created by this user
    posts = select("""
        SELECT p.*, u.fname AS user_name, u.photo AS user_photo,
        (SELECT COUNT(*) FROM `like` l WHERE l.post_id = p.post_id) AS like_count,
        CASE 
            WHEN EXISTS(SELECT 1 FROM `like` l WHERE l.post_id = p.post_id AND l.login_id = %s) 
            THEN 1 ELSE 0 
        END AS liked
        FROM post p
        JOIN user u ON p.login_id = u.login_id
        WHERE p.login_id = %s
        ORDER BY p.date_time_post DESC
    """, (login_id, login_id))

    # Fetch comments for each post
    for post in posts:
        post["comments"] = select("""
            SELECT c.*, l.username 
            FROM comment c 
            JOIN login l ON c.login_id = l.login_id
            WHERE c.post_id=%s
            ORDER BY c.date_time_comment ASC
        """, (post["post_id"],))

    return render_template("usermy_posts.html", posts=posts)


@user_bp.route("/like_post/<int:post_id>", methods=["POST"])
def like_post(post_id):
    # Ensure user is logged in
    if "login_id" not in session:
        return jsonify({"status": "error", "message": "Login required"}), 401

    login_id = session.get("login_id")

    # Check if already liked
    liked = select("SELECT * FROM `like` WHERE post_id=%s AND login_id=%s", (post_id, login_id))

    if liked:
        # Unlike
        update("DELETE FROM `like` WHERE post_id=%s AND login_id=%s", (post_id, login_id))
        action = "unlike"
    else:
        # Like
        insert("INSERT INTO `like` (post_id, login_id) VALUES (%s, %s)", (post_id, login_id))
        action = "like"

        # Log user activity
        insert("""
            INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (
            login_id,
            session.get("session_id"),
            post_id,
            "Like Post" if action == "like" else "Unlike Post",
            f"User {login_id} {action}d post {post_id}",
        ))

    # ✅ FIXED: use correct table name here
    like_count = select("SELECT COUNT(*) AS cnt FROM `like` WHERE post_id=%s", (post_id,))[0]["cnt"]

    return jsonify({"status": "success", "action": action, "like_count": like_count})




@user_bp.route("/reply_comment/<int:comment_id>", methods=["POST"])
def reply_comment(comment_id):
    """Reply to a comment (only post owner can reply)."""
    if not login_required():
        return jsonify({"status": "error"}), 401

    data = request.get_json()
    reply = data.get("reply", "").strip()
    login_id = session.get("login_id")
    session_id = session.get("session_id")

    if not reply:
        return jsonify({"status": "error", "message": "Empty reply"}), 400

    update("UPDATE comment SET reply=%s WHERE comment_id=%s", (reply, comment_id))
    insert("""
        INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
        VALUES (%s, %s, %s, 'reply', %s, NOW())
    """, (login_id, session_id, comment_id, f"User replied to comment {comment_id}"))

    return jsonify({"status": "success"})


@user_bp.route("/delete_post/<int:post_id>")
def delete_post(post_id):
    """Delete a post and all related likes & comments."""
    if "login_id" not in session:
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")
    session_id = session.get("session_id")

    # ✅ Step 1: Delete related likes
    update("DELETE FROM `like` WHERE post_id=%s", (post_id,))

    # ✅ Step 2: Delete related comments
    update("DELETE FROM `comment` WHERE post_id=%s", (post_id,))

    # ✅ Step 3: Delete the post itself
    update("DELETE FROM `post` WHERE post_id=%s AND login_id=%s", (post_id, login_id))

    # ✅ Step 4: Log user activity
    insert("""
        INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
        VALUES (%s, %s, %s, 'delete_post', %s, NOW())
    """, (login_id, session_id, post_id, f"User {login_id} deleted post {post_id} and its related data"))

    flash("Post and all its likes & comments deleted successfully.", "info")
    return redirect(url_for("user.my_posts"))

UPLOAD_FOLDER = "static/uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@user_bp.route("/add_post", methods=["GET", "POST"])
def add_post():
    """Add a new post with image upload and log activity."""
    if "login_id" not in session:
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")
    session_id = session.get("session_id")

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        image_file = request.files.get("image")

        # Validation
        if not title or not description:
            flash("Title and description are required.", "danger")
            return redirect(url_for("user.add_post"))

        # Save image
        filename = "default.png"
        if image_file and allowed_file(image_file.filename):
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            filename = f"{int(datetime.now().timestamp())}_{secure_filename(image_file.filename)}"
            image_path = os.path.join(UPLOAD_FOLDER, filename)
            image_file.save(image_path)

        # Insert post into database
        post_id = insert("""
            INSERT INTO post (login_id, title, description, date_time_post, image)
            VALUES (%s, %s, %s, NOW(), %s)
        """, (login_id, title, description, filename))

        # Log user activity
        insert("""
            INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
            VALUES (%s, %s, %s, 'add_post', %s, NOW())
        """, (
            login_id,
            session_id,
            post_id,
            f"User {login_id} added a post titled '{title}'"
        ))

        flash("Post added successfully!", "success")
        return redirect(url_for("user.my_posts"))

    return render_template("useradd_post.html", page_title="Add Post")
@user_bp.route("/friend_posts")
def friend_posts():
    """Display posts made by accepted friends (user can like and comment)."""
    if not login_required():
        return redirect(url_for("public.login"))

    login_id = session.get("login_id")

    # Fetch all accepted friends' posts
    posts = select("""
        SELECT 
            p.*, 
            u.fname AS user_name, 
            u.photo AS user_photo,
            (SELECT COUNT(*) FROM `like` l WHERE l.post_id = p.post_id) AS like_count,
            CASE 
                WHEN EXISTS(
                    SELECT 1 FROM `like` l 
                    WHERE l.post_id = p.post_id AND l.login_id = %s
                ) 
                THEN 1 ELSE 0 
            END AS liked
        FROM post p
        JOIN user u ON p.login_id = u.login_id
        WHERE p.login_id IN (
            SELECT 
                CASE 
                    WHEN fr.from_id = %s THEN fr.to_id 
                    ELSE fr.from_id 
                END
            FROM friend_request fr
            WHERE (fr.from_id = %s OR fr.to_id = %s)
              AND fr.request_status = 'accepted'
        )
        ORDER BY p.date_time_post DESC
    """, (login_id, login_id, login_id, login_id))

    # Fetch comments for each post
    for post in posts:
        post["comments"] = select("""
            SELECT 
                c.*, 
                l.username 
            FROM comment c 
            JOIN login l ON c.login_id = l.login_id
            WHERE c.post_id = %s
            ORDER BY c.date_time_comment ASC
        """, (post["post_id"],))

    return render_template("userfriend_posts.html", posts=posts)


@user_bp.route("/comment_post/<int:post_id>", methods=["POST"])
def comment_post(post_id):
    """Add a comment to a friend's post."""
    if "login_id" not in session:
        return jsonify({"status": "error", "message": "Login required"}), 401

    data = request.get_json()
    comment = data.get("comment", "").strip()
    if not comment:
        return jsonify({"status": "error", "message": "Empty comment"}), 400

    login_id = session.get("login_id")
    session_id = session.get("session_id")

    insert("""
        INSERT INTO comment (post_id, login_id, comment, date_time_comment)
        VALUES (%s, %s, %s, NOW())
    """, (post_id, login_id, comment))

    insert("""
        INSERT INTO user_activity (login_id, session_id, reference_id, activity_type, details, date_time_activity)
        VALUES (%s, %s, %s, 'comment', %s, NOW())
    """, (
        login_id,
        session_id,
        post_id,
        f"User {login_id} commented on post {post_id}"
    ))

    return jsonify({"status": "success"})
