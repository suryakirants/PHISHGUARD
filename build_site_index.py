# =========================================
# build_site_index.py — Enhanced TF-IDF Index Builder
# =========================================
from bs4 import BeautifulSoup
import re, pickle, requests
from sklearn.feature_extraction.text import TfidfVectorizer
from scipy import sparse
import database  # ✅ your DB helper

# ---------- HTML Cleaner ----------
def clean_html(html):
    """Extracts meaningful text + structural tags for layout similarity."""
    soup = BeautifulSoup(html or "", "html.parser")

    # Remove irrelevant content
    for tag in soup(["script", "style", "noscript", "iframe", "meta", "link"]):
        tag.decompose()

    # Visible text
    text = soup.get_text(separator=" ")
    text = re.sub(r"\s+", " ", text).lower()

    # Tag structure to preserve form/layout pattern
    tags = " ".join([t.name for t in soup.find_all()])
    combined = f"{text} {tags}"
    return combined.strip()


# ---------- Index Builder ----------
def build_index():
    print("🔍 [Startup] Building TF-IDF site index...")

    try:
        rows = database.select("SELECT site_id, site_name, site_url FROM sites")
    except Exception as e:
        print(f"❌ Failed to fetch sites from DB: {e}")
        return

    if not rows:
        print("⚠️ No sites found in DB — skipping index build.")
        return

    corpus, meta = [], []
    for row in rows:
        try:
            url = row["site_url"]
            resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                print(f"⚠️ Skipped {url}: HTTP {resp.status_code}")
                continue

            cleaned = clean_html(resp.text)
            if len(cleaned) < 50:
                print(f"⚠️ Skipped {url}: Too little text content.")
                continue

            corpus.append(cleaned)
            meta.append(row)
            print(f"✅ Indexed {row['site_name']}")

        except Exception as e:
            print(f"⚠️ Failed {row['site_url']}: {e}")

    if not corpus:
        print("⚠️ No valid HTML fetched. Exiting.")
        return

    # Stronger TF-IDF with n-grams (1–3) + sublinear scaling for short texts
    vec = TfidfVectorizer(ngram_range=(1, 3), max_features=50000, sublinear_tf=True)
    X = vec.fit_transform(corpus)

    # Save all artifacts
    sparse.save_npz("site_vectors.npz", X)
    with open("vectorizer.pkl", "wb") as f:
        pickle.dump(vec, f)
    with open("site_meta.pkl", "wb") as f:
        pickle.dump(meta, f)

    print(f"✅ TF-IDF index built for {len(meta)} sites.")
    print("📁 Files created: site_vectors.npz, vectorizer.pkl, site_meta.pkl")


# ---------- CLI Run ----------
if __name__ == "__main__":
    build_index()
