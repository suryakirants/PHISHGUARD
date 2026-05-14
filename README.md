# PhishGuard

## Phishing Detection & Honeypot Awareness Simulation Platform

PhishGuard is a cybersecurity-focused phishing detection and awareness simulation platform developed using Flask, MySQL, browser extension monitoring, TF-IDF based phishing detection, and honeypot-based phishing analysis techniques.

The project demonstrates how phishing login pages imitate legitimate websites and how browser-side phishing detection systems can identify suspicious pages before real users submit credentials.

When a suspicious login page is detected:
- The victim is immediately redirected to the genuine SafeSphere website
- No real user credentials are collected
- The backend automatically submits pre-configured honeypot credentials for phishing-awareness monitoring and attacker behavior simulation

The project also demonstrates how administrators can monitor suspicious activity, phishing attempts, honeypot credential usage, and simulated attacker behavior through dashboards and reports.

This project was developed strictly for educational purposes, phishing awareness training, and defensive cybersecurity research within controlled environments.

---

# Features

- Browser extension based phishing detection
- TF-IDF based phishing page similarity analysis
- HTML structure and tag comparison
- Domain mismatch detection
- Automatic redirect to genuine website
- Honeypot credential deployment
- Round-robin honeypot credential rotation
- Flask backend integration
- MySQL logging and monitoring
- Honeypot account management
- Genuine user account management
- Admin dashboard and monitoring panel
- PDF report generation
- Activity logging and analytics
- Real-time Socket.IO chat system
- Responsive frontend UI

---

# Technologies Used

## Backend
- Python
- Flask
- Flask-SocketIO
- Flask-CORS

## Frontend
- HTML
- CSS
- JavaScript

## Database
- MySQL
- SQLyog

## Browser Extension
- Chrome Extension APIs
- JavaScript

## Security Concepts Demonstrated
- Phishing awareness simulation
- Honeypot accounts
- Browser-side phishing detection
- TF-IDF similarity analysis
- Cosine similarity matching
- Redirect-based phishing workflows
- Suspicious login monitoring
- Honeypot reporting

---

# Project Structure

```text
PHISHGUARD/
│
├── backend/
├── extension/
├── safesphere-demo/
├── screenshots/
├── phishguard.sql
├── requirements.txt
├── README.md
└── .gitignore
```

---

# How PhishGuard Works

```text
Victim Opens Suspicious Login Page
                ↓
Browser Extension Detects Login Form
                ↓
HTML Compared Against Indexed Genuine Sites
                ↓
TF-IDF Similarity + Domain Comparison Performed
                ↓
If Domain Mismatch Detected:
    - Victim Redirected Immediately
    - No Real Credentials Collected
                ↓
Backend Automatically Deploys Honeypot Credentials
                ↓
Credentials Selected From cred Table
Using Round-Robin Rotation
                ↓
Simulated Attacker Login Activity Monitored
                ↓
Admin Views Reports & Monitoring Dashboard
```

---

# TF-IDF Based Detection Engine

PhishGuard uses a TF-IDF based phishing detection engine to compare suspicious webpages against indexed legitimate websites.

The detection workflow includes:
- HTML cleaning and normalization
- DOM tag extraction
- TF-IDF vectorization
- Cosine similarity scoring
- Domain comparison
- Similarity threshold evaluation

Legitimate websites are stored in the database and indexed automatically at startup.

The browser extension sends suspicious page HTML and metadata to the backend where:
- `cred_manager.py`
- TF-IDF vectors
- and indexed site data

are used to determine whether a webpage is genuine or phishing.

If a webpage closely resembles a legitimate indexed website but is hosted on a different domain, it is classified as a phishing page.

---

# Honeypot Credential System

PhishGuard does not collect real user credentials.

Instead:
- Victims are redirected before entering credentials
- The backend automatically submits honeypot credentials

The honeypot credentials:
- Are stored in the `cred` table
- Are rotated using a round-robin mechanism
- Are monitored by the administrator for phishing-awareness analysis

This ensures:
- Safe phishing simulation
- Controlled monitoring
- No real credential collection

---

# Genuine Users

Genuine users can:
- Register and login
- Create posts
- Send friend requests
- Chat with other users
- Submit feedback
- Use social media functionality normally

---

# Honeypot Users

Honeypot users are monitored accounts used for phishing-awareness simulations.

Honeypot users:
- Are tracked by administrators
- Generate monitoring reports
- Simulate suspicious login activity
- Are used for automatic honeypot credential deployment

## Important

You must create honeypot users from the admin dashboard before testing phishing detection.

Without honeypot users:
- Phishing detection workflow will not complete
- Automatic credential deployment will not occur
- Monitoring reports will remain empty

## Restriction

Honeypot users cannot interact directly with genuine users.

This separation maintains a controlled phishing-awareness environment.

---

# Screenshots

## Landing Page

![Landing Page](screenshots/landing-page.png)

---

## Browser Extension Loaded

![Extension Loaded](screenshots/extension-loaded.png)

---

## Admin Dashboard

![Admin Dashboard](screenshots/admin-dashboard.png)

---

## Honeypot Dashboard

![Honeypot Dashboard](screenshots/honeypot-dashboard.png)

---

## Phishing Detection Warning

![Phishing Detection](screenshots/phishing-detection-warning.png)

---

## Backend Honeypot Logging

![Backend Logging](screenshots/backend-honeypot-logging.png)

---

## Honeypot Activity Report

![Report](screenshots/honeypot-report.png)

---

# Demo Video

A demonstration video of the phishing-awareness workflow is available inside the screenshots folder.

```text
screenshots/phishguard-demo.mp4
```

The demo video demonstrates:
- Running the genuine SafeSphere platform
- Loading the browser extension
- Phishing detection workflow
- Automatic redirect behavior
- Honeypot credential deployment
- Backend logging
- Admin monitoring and reporting

---

# Requirements

## Software Requirements

Install the following before running the project:
- Python 3.x
- WAMP Server
- MySQL
- Google Chrome
- SQLyog (recommended)

---

# Python Dependencies

Install required packages:

```bash
pip install -r requirements.txt
```

---

# Setup Guide

## Step 1 — Start WAMP Server

Start:
- Apache
- MySQL

Verify MySQL is running properly.

---

## Step 2 — Create Database

Open SQLyog or MySQL terminal and run:

```sql
CREATE DATABASE phishguard;
```

---

## Step 3 — Import Database

Import:

```text
phishguard.sql
```

into the:

```text
phishguard
```

database.

---

## Step 4 — Configure Database Connection

Open:

```text
backend/database.py
```

Update credentials:

```python
DB_USER = "root"
DB_PASSWORD = "your_password"
DB_HOST = "localhost"
DB_NAME = "phishguard"
```

---

## Step 5 — Run Genuine SafeSphere Platform

Navigate to:

```text
backend/
```

Run:

```bash
python main.py
```

Open:

```text
http://127.0.0.1:5000
```

Verify the genuine site is working correctly.

---

## Step 6 — Login As Admin

Use:

```text
username: admin
password: admin@123
```

---

## Step 7 — Create Honeypot Users

Create honeypot users from the admin dashboard before testing phishing detection.

Honeypot users are required because:
- The backend selects credentials from the `cred` table
- Honeypot credentials are automatically deployed
- Round-robin credential rotation depends on them
- Monitoring reports depend on them

Without honeypot users:
- Automatic fake credential submission will fail
- Phishing workflow will not complete correctly
- Reports will remain empty

---

## Step 8 — Create Genuine Users

Create genuine users for normal SafeSphere interaction testing.

Genuine users can:
- Create posts
- Send requests
- Chat
- Interact normally

---

## Step 9 — Setup Browser Extension

Open Chrome:

```text
chrome://extensions/
```

Enable:

```text
Developer Mode
```

Click:

```text
Load unpacked
```

Select the:

```text
extension/
```

folder.

Verify the extension loads successfully.

---

## Step 10 — Run Phishing Awareness Demo

Navigate to:

```text
safesphere-demo/
```

Run:

```bash
python main.py
```

The server will display the LAN IP address.

Example:

```text
http://192.168.x.x:8002
```

---

# Testing Workflow

1. Start the genuine SafeSphere platform
2. Login as admin
3. Create honeypot users
4. Create genuine users
5. Load the browser extension
6. Run the phishing-awareness demo server
7. Open the phishing demo page
8. Extension detects suspicious login page
9. HTML compared against indexed site vectors
10. Victim redirected immediately
11. Backend automatically deploys honeypot credentials
12. Credentials selected from `cred` table using round-robin rotation
13. Backend logs phishing-awareness activity
14. Admin monitors reports and dashboards

---

# Reports & Monitoring

The admin dashboard provides:
- Honeypot monitoring
- Suspicious login tracking
- Credential activity reports
- Activity analytics
- PDF report generation
- Feedback monitoring
- User management
- Phishing-awareness monitoring

---

# Security Notes

- This project uses demo/sample credentials only
- No real user credentials are collected
- Victims are redirected before credential submission
- Only honeypot accounts are used for phishing-awareness simulation
- The project is intended strictly for controlled educational environments

---

# Future Improvements

- Machine learning based phishing detection
- Real-time threat intelligence integration
- Advanced browser-side analysis
- Domain reputation scoring
- Email phishing detection
- Admin alert notifications
- SIEM integration

---

# Disclaimer

This repository was created strictly for educational purposes, phishing awareness training, and defensive cybersecurity research.

The project demonstrates phishing detection concepts, honeypot workflows, browser extension monitoring, and phishing-awareness simulation within controlled environments only.

The author does not encourage or support malicious phishing activities, credential theft, or unauthorized access.

---

# Author

Suryakiran T S  
Cyber Security Analyst