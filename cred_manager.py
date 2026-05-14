# ======================================================
# cred_manager.py — Enhanced with TF-IDF HTML + Tag Matching
# ======================================================
from flask import Blueprint, request, jsonify
from urllib.parse import urlparse, urljoin
import requests, socket, ipaddress, re, pickle, os
import database
from bs4 import BeautifulSoup
from sklearn.metrics.pairwise import cosine_similarity
from scipy import sparse
from security_utils import decrypt   # ⭐ ADD THIS AT THE TOP


cred_manager_bp = Blueprint("cred_manager", __name__)

# ======================================================
# 🔧 CONFIG
# ======================================================
HTML_SIMILARITY_THRESHOLD = 0.45   # lowered for realistic phishing clones
ALLOWED_SCHEMES = ("http", "https")
INDEX_VECTORS_FILE = "site_vectors.npz"
INDEX_VECTORIZER_FILE = "vectorizer.pkl"
INDEX_META_FILE = "site_meta.pkl"

# ======================================================
# ⚡ FAST LOAD OF TF-IDF INDEX (cached in memory)
# ======================================================
_vectorizer = None
_site_vectors = None
_site_meta = None

def _load_index():
    """Lazy-load TF-IDF artifacts into memory once."""
    global _vectorizer, _site_vectors, _site_meta
    if _vectorizer is not None:
        return
    try:
        if all(os.path.exists(f) for f in [INDEX_VECTORIZER_FILE, INDEX_VECTORS_FILE, INDEX_META_FILE]):
            with open(INDEX_VECTORIZER_FILE, "rb") as f:
                _vectorizer = pickle.load(f)
            _site_vectors = sparse.load_npz(INDEX_VECTORS_FILE)
            with open(INDEX_META_FILE, "rb") as f:
                _site_meta = pickle.load(f)
            print(f"[PhishGuard] ✅ Loaded TF-IDF index for {_site_vectors.shape[0]} sites.")
        else:
            print("[PhishGuard] ⚠️ No index files found — fallback comparison only.")
    except Exception as e:
        print(f"[PhishGuard] ❌ Failed to load TF-IDF index: {e}")

# ======================================================
# 🧹 CLEAN HTML (same logic as build_site_index)
# ======================================================
def clean_html(html):
    """Match build_site_index cleaning — includes tag layout for better accuracy."""
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe", "meta", "link"]):
        tag.decompose()
    text = soup.get_text(separator=" ")
    text = re.sub(r"\s+", " ", text).lower()
    tags = " ".join([t.name for t in soup.find_all()])
    return f"{text} {tags}".strip()

# ======================================================
# 🔍 LOGIN PAGE DETECTION
# ======================================================
def page_has_password(inputs, html):
    for inp in inputs or []:
        if (inp.get("type") or "").lower() == "password":
            return True
    return "type=\"password\"" in (html or "").lower()

def page_has_username(inputs, html):
    for inp in inputs or []:
        itype = (inp.get("type") or "").lower()
        name = (inp.get("name") or "").lower()
        iid = (inp.get("id") or "").lower()
        placeholder = (inp.get("placeholder") or "").lower()
        if itype in ("text", "email"):
            return True
        for token in ("user", "username", "email", "login"):
            if token in name or token in iid or token in placeholder:
                return True
    return any(t in (html or "").lower() for t in ["name=\"username\"", "id=\"username\"", "name=\"email\""])

def page_has_submit(forms, html):
    for f in forms or []:
        for inp in f.get("inputs", []) or []:
            itype = (inp.get("type") or "").lower()
            name = (inp.get("name") or "").lower()
            iid = (inp.get("id") or "").lower()
            if itype in ("submit", "button"):
                return True
            for token in ("submit", "login", "signin", "sign-in"):
                if token in name or token in iid:
                    return True
    return "submit" in (html or "").lower()

def is_login_page(inputs, forms, html):
    return page_has_password(inputs, html) and (page_has_username(inputs, html) or page_has_submit(forms, html))

# ======================================================
# 🔐 SECURITY: ALLOWED TARGET VALIDATION
# ======================================================
def is_allowed_target(url):
    try:
        parsed = urlparse(url)
        if parsed.scheme.lower() not in ALLOWED_SCHEMES:
            return False, "invalid_scheme"

        hostname = parsed.hostname
        if not hostname:
            return False, "no_hostname"

        addrs = {res[4][0] for res in socket.getaddrinfo(hostname, None)}

        for addr in addrs:
            ip = ipaddress.ip_address(addr)

            # ⭐ ALLOW private, loopback, and local IPs (college project)
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                return True, "allowed_local_ip"

            # ❗ Still block dangerous ranges
            if ip.is_multicast or ip.is_reserved:
                return False, f"blocked_ip_{addr}"

        return True, "ok"

    except Exception as e:
        return False, str(e)


# ======================================================
# 🧠 TF-IDF SIMILARITY
# ======================================================
def tfidf_similarity(page_html):
    """Compute similarity between given HTML and known site corpus."""
    _load_index()
    if not (_vectorizer and _site_vectors is not None and _site_meta):
        return None, 0.0

    cleaned = clean_html(page_html)
    vec = _vectorizer.transform([cleaned])
    sims = cosine_similarity(vec, _site_vectors).flatten()

    # Best match and score
    best_idx = sims.argmax()
    best_score = sims[best_idx]
    best_site = _site_meta[best_idx]

    print(f"[PhishGuard] 🧮 TF-IDF top match: {best_site['site_name']} (score={best_score:.4f})")
    return best_site, float(best_score)

# ======================================================
# 🧾 MAIN CHECK
# ======================================================
@cred_manager_bp.route("/check_page", methods=["POST"])
def check_page():
    payload = request.get_json() or {}
    url = payload.get("url", "")
    inputs = payload.get("inputs", [])
    forms = payload.get("forms", [])
    html = payload.get("html", "") or ""

    print(f"[PhishGuard] /check_page called for {url}")

    # 1️⃣ Detect login page
    if not is_login_page(inputs, forms, html):
        return jsonify({"action": "noop", "reason": "not_login"}), 200

    # 2️⃣ Compare using TF-IDF
    best_site, best_score = tfidf_similarity(html)
    if not best_site:
        return jsonify({"action": "noop", "reason": "no_sites"}), 200

    # 3️⃣ If similarity below threshold → ignore
    if best_score < HTML_SIMILARITY_THRESHOLD:
        return jsonify({"action": "noop", "reason": "low_similarity", "score": best_score}), 200

    # 4️⃣ Compare domains
    def normalize_host(u):
        p = urlparse(u)
        host = (p.hostname or "").lower()
        return host[4:] if host.startswith("www.") else host

    genuine = normalize_host(best_site["site_url"])
    current = normalize_host(url)

    if genuine == current:
        return jsonify({
            "action": "noop",
            "reason": "genuine_site",
            "detected_site": best_site,
            "similarity": best_score
        }), 200

    # 5️⃣ Phishing detected
    print(f"[PhishGuard] ⚠️ Phishing detected! fake={current} mimics={genuine}")

    # If mimics our own site → send decoy credentials
    if "safesphere" in (best_site["site_name"] or "").lower():
        cred = database.select(
            "SELECT c.cred_id, l.username, l.password "
            "FROM cred c JOIN login l ON c.login_id=l.login_id "
            "ORDER BY c.count ASC LIMIT 1"
        )
        if cred:
            cred = cred[0]
            database.update("UPDATE cred SET count=count+1 WHERE cred_id=%s", (cred["cred_id"],))
            form_action = forms[0]["action"] if forms else ""

            # 🔍 Debug: Check is_allowed_target result
            allowed, reason = is_allowed_target(url)
            print("[DEBUG] is_allowed_target:", allowed, reason)

            if allowed:
                try:
                    post_url = urljoin(url, form_action)

                    # 🔍 Debug: Show POST destination
                    print("[DEBUG] Sending decoy credentials to:", post_url)

                    decoy_username = cred["username"]
                    decoy_password = decrypt(cred["password"])   # ⭐ DECRYPT PASSWORD BEFORE SENDING

                    requests.post(post_url, data={
                        "username": decoy_username,
                        "password": decoy_password
                    }, timeout=8)


                    print("[PhishGuard] ✅ Submitted decoy credentials successfully.")
                except Exception as e:
                    print(f"[PhishGuard] ⚠️ Decoy submit failed: {e}")

    alert = (
        f"⚠️ This page mimics {best_site['site_name']} but is hosted elsewhere! "
        f"You'll be redirected to the genuine site."
    )
    return jsonify({
        "action": "report_and_redirect",
        "detected_site": best_site,
        "similarity": best_score,
        "alert_message": alert,
        "redirect_to": best_site["site_url"]
    }), 200

# ======================================================
# 🔗 REGISTER BLUEPRINT
# ======================================================
def register_routes(app):
    app.register_blueprint(cred_manager_bp)
