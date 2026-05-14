// ======================================================
// content.js — Advanced Phishing Detection Content Script
// Detects dynamic login pages (Facebook, Instagram, etc.)
// Sends sanitized snapshot to backend for TF-IDF analysis
// ======================================================

(async function () {
  const BACKEND_URL = "http://127.0.0.1:5000/check_page"; // your Flask backend
  const WAIT_MS = 8000; // wait longer for dynamic React/SPA logins

  function L(...args) {
    console.log("[PhishGuard]", ...args);
  }

  // ======================================================
  // 🧩 1️⃣ PASSWORD FIELD DETECTION
  // ======================================================
  function hasPasswordInput(doc = document) {
    if (doc.querySelector("input[type='password']")) return true;

    return Array.from(doc.querySelectorAll("input")).some((el) => {
      const t = (el.type || "").toLowerCase();
      if (t === "password") return true;

      const label = (
        el.placeholder ||
        el.getAttribute("aria-label") ||
        el.getAttribute("name") ||
        el.getAttribute("id") ||
        ""
      ).toLowerCase();

      return label.includes("password") || label.includes("passcode");
    });
  }

  // ======================================================
  // 👤 2️⃣ USERNAME / EMAIL / PHONE FIELD DETECTION
  // ======================================================
  function hasUsernameLikeInput(doc = document) {
    const tokens = [
      "user", "username", "email", "login", "phone", "mobile",
      "number", "account", "id", "handle"
    ];

    return Array.from(doc.querySelectorAll("input, textarea")).some((el) => {
      const t = (el.type || "").toLowerCase();
      if (t === "hidden" || t === "password") return false;

      const attrs = [
        el.name || "",
        el.id || "",
        el.placeholder || "",
        el.getAttribute("aria-label") || "",
        el.getAttribute("autocomplete") || "",
      ].join(" ").toLowerCase();

      // Match typical login field patterns
      if (tokens.some((tk) => attrs.includes(tk))) return true;
      return /(email|phone|user|account|login|id)/.test(attrs);
    });
  }

  // ======================================================
  // 🔘 3️⃣ SUBMIT BUTTON DETECTION
  // ======================================================
  function hasSubmitButton(doc = document) {
    if (doc.querySelector("button[type='submit'], input[type='submit']")) return true;

    return Array.from(doc.querySelectorAll("button, input")).some((el) => {
      const t = (el.type || "").toLowerCase();
      if (t === "submit" || t === "button") return true;
      const txt = (el.textContent || el.value || "").toLowerCase();
      return /login|log in|sign in|signin|submit|continue|next/.test(txt);
    });
  }

  // ======================================================
  // 🧠 4️⃣ FORM SNAPSHOT GENERATOR
  // ======================================================
  function buildSnapshot(doc = document) {
    // Backup aria-labels as placeholders if missing
    Array.from(doc.querySelectorAll("input")).forEach((el) => {
      if (!el.placeholder && el.getAttribute("aria-label"))
        el.placeholder = el.getAttribute("aria-label");
    });

    const forms = Array.from(doc.forms || []).map((form) => {
      const inputs = Array.from(form.elements || []).map((el) => ({
        name: el.name || null,
        id: el.id || null,
        type: el.type || null,
        placeholder: el.placeholder || null,
        ariaLabel: el.getAttribute("aria-label") || null,
      }));
      return {
        action: form.getAttribute("action") || "",
        method: (form.getAttribute("method") || "").toLowerCase(),
        inputs,
      };
    });

    const inputs = forms.flatMap((f) => f.inputs);
    const html = doc.documentElement ? doc.documentElement.outerHTML : "";
    return { forms, inputs, html };
  }

  // ======================================================
  // ⏳ 5️⃣ WAIT FOR LOGIN FIELDS (Dynamic/SPA Pages)
  // ======================================================
  function waitForLoginFields(timeout = WAIT_MS) {
    return new Promise((resolve) => {
      if (hasPasswordInput() && (hasUsernameLikeInput() || hasSubmitButton()))
        return resolve(true);

      const obs = new MutationObserver(() => {
        if (hasPasswordInput() && (hasUsernameLikeInput() || hasSubmitButton())) {
          obs.disconnect();
          resolve(true);
        }
      });

      obs.observe(document, { childList: true, subtree: true });
      setTimeout(() => {
        obs.disconnect();
        resolve(false);
      }, timeout);
    });
  }

  // ======================================================
  // 🚀 6️⃣ MAIN DETECTION & REPORT LOGIC
  // ======================================================
  async function detectAndSend() {
    try {
      L("Starting detection on", window.location.href);

      const appeared = await waitForLoginFields();
      if (!appeared) {
        L("No login fields found after waiting — skipping page.");
        return;
      }

      const hasPwd = hasPasswordInput();
      const hasUser = hasUsernameLikeInput();
      const hasSubmit = hasSubmitButton();
      L("Heuristic results:", { hasPwd, hasUser, hasSubmit });

      if (!hasPwd || (!hasUser && !hasSubmit)) {
        L("Not a login page — skipping.");
        return;
      }

      // Build snapshot and send
      const { forms, inputs, html } = buildSnapshot();
      const payload = {
        url: window.location.href,
        inputs,
        forms,
        html,
        user_agent: navigator.userAgent,
        ts: Date.now(),
      };

      L("Sending snapshot to backend →", BACKEND_URL);
      const resp = await fetch(BACKEND_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "omit",
      });

      if (!resp.ok) {
        L("Backend returned non-OK status:", resp.status);
        return;
      }

      const data = await resp.json();
      L("Backend response:", data);

      if (data.action === "noop" || data.action === "our_site") return;

      // Handle phishing response
      if (data.action === "report_and_redirect" || data.action === "submit_done") {
        const redirectTo = data.redirect_to || "http://127.0.0.1:5000/login";
        const alertMsg =
          data.alert_message ||
          "⚠️ Suspicious login page detected! Redirecting to genuine site...";
        alert(alertMsg);
        window.location.href = redirectTo;
      }
    } catch (err) {
      console.error("[PhishGuard] content.js error:", err);
    }
  }

  // ======================================================
  // 🔄 7️⃣ HANDLE SPA (Single Page App) NAVIGATIONS
  // ======================================================
  let lastUrl = location.href;
  new MutationObserver(() => {
    const url = location.href;
    if (url !== lastUrl) {
      L("URL changed (SPA navigation):", lastUrl, "→", url);
      lastUrl = url;
      setTimeout(detectAndSend, 500);
    }
  }).observe(document, { subtree: true, childList: true });

  // ======================================================
  // 🏁 INITIALIZE
  // ======================================================
  setTimeout(detectAndSend, 300);
})();
