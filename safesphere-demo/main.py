# main.py -- minimal fake login server for local testing
# Educational phishing-awareness simulation server

from flask import Flask, render_template, request, redirect
import sys
import os
import socket

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = "dev-secret-for-testing-only"

# ------------------------
# Config
# ------------------------

# URL of genuine/original login page
GENUINE_LOGIN_URL = os.environ.get(
    "GENUINE_LOGIN_URL",
    "http://127.0.0.1:5000/login"
)

# Server configuration
PHISHTEST_HOST = os.environ.get("PHISHTEST_HOST", "0.0.0.0")
PHISHTEST_PORT = int(os.environ.get("PHISHTEST_PORT", 8002))
PHISHTEST_DEBUG = os.environ.get(
    "PHISHTEST_DEBUG",
    "true"
).lower() in ("1", "true", "yes")

# ------------------------
# Utility Function
# ------------------------

def get_local_ip():
    """
    Get LAN/local IP address
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]

    except Exception:
        ip = "127.0.0.1"

    finally:
        s.close()

    return ip

# ------------------------
# Routes
# ------------------------

@app.route("/", methods=["GET"])
def index():
    """
    Render fake login page
    """
    return render_template(
        "signin.html",
        submit_action="/fake_submit"
    )

@app.route("/fake_submit", methods=["POST"])
def fake_submit():
    """
    Capture submitted credentials (simulation/demo)
    """

    username = request.form.get("username", "")
    password = request.form.get("password", "")

    # Print to console
    print(
        f"[PHISHTEST] Received credentials -> "
        f"Username: {username}  Password: {password}",
        file=sys.stdout
    )

    sys.stdout.flush()

    # Redirect user to genuine login page
    return redirect(GENUINE_LOGIN_URL)

# ------------------------
# Run Server
# ------------------------

if __name__ == "__main__":

    local_ip = get_local_ip()

    print("\n======================================")
    print("      PHISHTEST SERVER STARTED")
    print("======================================")
    print(f"Fake Login Page : http://{local_ip}:{PHISHTEST_PORT}/")
    print(f"Redirect Target : {GENUINE_LOGIN_URL}")
    print(f"Debug Mode      : {PHISHTEST_DEBUG}")
    print("======================================\n")

    # Listen on all interfaces
    app.run(
        host=PHISHTEST_HOST,
        port=PHISHTEST_PORT,
        debug=PHISHTEST_DEBUG
    )