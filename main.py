# ===============================
# main.py — PhishGuard Main App
# ===============================
from flask import Flask
from flask_cors import CORS
from datetime import datetime
from flask_socketio import emit, join_room
from socket_instance import socketio  # ✅ Shared instance
import cred_manager
import threading
import os

# ------------------------
# Flask App Setup
# ------------------------
app = Flask(__name__)
app.secret_key = "replace_with_a_strong_secret"
CORS(app)

# ✅ Attach Socket.IO
socketio.init_app(app, cors_allowed_origins="*", async_mode="threading")

# ------------------------
# Import Blueprints
# ------------------------
from public import public
from user import user_bp
from admin import admin_bp

# ------------------------
# Register Blueprints
# ------------------------
app.register_blueprint(public, url_prefix="/")
app.register_blueprint(user_bp, url_prefix="/user")
app.register_blueprint(admin_bp, url_prefix="/admin")

# ------------------------
# Prevent Caching
# ------------------------
@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# ------------------------
# Register Credential Manager Routes
# ------------------------
cred_manager.register_routes(app)


# =======================================================
# 🧠 AUTO BUILD SITE INDEX (TF-IDF)
# =======================================================
def build_site_index():
    """Run external build_site_index.py to build TF-IDF index at startup."""
    try:
        import build_site_index
        # Skip rebuild if files already exist (for faster restarts)
        if (
            os.path.exists("vectorizer.pkl")
            and os.path.exists("site_meta.pkl")
            and os.path.exists("site_vectors.npz")
        ):
            print("✅ [Startup] TF-IDF index already exists — skipping rebuild.")
            return

        print("🔍 [Startup] Building TF-IDF site index (this may take a few seconds)...")
        build_site_index.build_index()
    except Exception as e:
        print(f"❌ Failed to run build_site_index.py: {e}")


def run_build_index_async():
    """Run index build process in a background thread."""
    thread = threading.Thread(target=build_site_index)
    thread.daemon = True
    thread.start()


# =======================================================
# ✅ SOCKET.IO CHAT EVENTS
# =======================================================
@socketio.on("join")
def handle_join(data):
    room = data.get("room")
    if room:
        join_room(room)
        print(f"✅ User joined room: {room}")
        emit("system_message", {"info": f"Joined {room}"}, room=room)


@socketio.on("send_message")
def handle_send_message(data):
    room = data.get("room")
    message = data.get("message", "").strip()
    sender_id = data.get("sender_id")
    receiver_id = data.get("receiver_id")
    timestamp = data.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not (room and message and sender_id and receiver_id):
        print("⚠️ Invalid message data — skipped emit.")
        return

    print(f"💬 [{room}] {sender_id} → {receiver_id}: {message} ({timestamp})")

    emit(
        "receive_message",
        {
            "message": message,
            "sender_id": sender_id,
            "receiver_id": receiver_id,
            "timestamp": timestamp,
        },
        room=room,
        include_self=True,
    )



# =======================================================
# ✅ APP LAUNCHER
# =======================================================
if __name__ == "__main__":
    print("🚀 Flask-SocketIO Server Running → http://localhost:5000")

    # 🧠 Build TF-IDF site index in background
    run_build_index_async()

    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
