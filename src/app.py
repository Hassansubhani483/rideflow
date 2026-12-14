"""
RideFlow — Flask Web Application

Run:
    pip install flask mysql-connector-python
    python app.py

Ensure MySQL is running and both SQL files have been executed.
"""


from flask import (Flask, render_template_string, request, redirect,
                   url_for, session, flash, jsonify)
import mysql.connector
from functools import wraps

app = Flask(__name__)
app.secret_key = __import__("os").environ["FLASK_SECRET_KEY"]

# ── DB Config ─────────────────────────────────────────────────
# ── Cloud DB Config (Aiven) ────────────────────────────────────
# Replace the placeholder values below with your Aiven credentials.
# Download ca.pem from the Aiven console and place it next to app.py.
import os

DB_CONFIG = {
    "host":         os.environ.get("DB_HOST", "127.0.0.1"),
    "port":         int(os.environ.get("DB_PORT", 3306)),
    "user":         os.environ.get("DB_USER", "root"),
    "password":     os.environ["DB_PASSWORD"],
    "database":     "rideflow",
    "charset":      "utf8mb4",
    "ssl_ca":       os.environ.get("DB_SSL_CA", "ca.pem"),   # path to CA cert downloaded from Aiven
    "ssl_disabled": False,
}

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

def query(sql, args=(), one=False, commit=False):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute(sql, args)
    if commit:
        db.commit()
        db.close()
        return
    result = cur.fetchone() if one else cur.fetchall()
    db.close()
    return result

def callproc(proc, args=()):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.callproc(proc, args)
    result = []
    for rs in cur.stored_results():
        result = rs.fetchall()
    db.close()
    return result

# ── Auth helpers ──────────────────────────────────────────────
def login_required(roles=None):
    def decorator(f):
        @wraps(f)
        def wrapped(*a, **kw):
            if "user_id" not in session:
                flash("Please log in first.", "warning")
                return redirect(url_for("login"))
            if roles and session.get("role") not in roles:
                flash("Access denied.", "danger")
                return redirect(url_for("dashboard"))
            return f(*a, **kw)
        return wrapped
    return decorator


# ──────────────────────────────────────────────────────────────
# BASE TEMPLATE
# ──────────────────────────────────────────────────────────────
BASE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>RideFlow — {{ title }}</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.css" rel="stylesheet">
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
  <style>
    :root {
      --rf-primary: #00c853;
      --rf-primary-dark: #00972f;
      --rf-primary-glow: rgba(0,200,83,0.18);
      --rf-dark: #0a0f0d;
      --rf-dark2: #111a14;
      --rf-dark3: #182119;
      --rf-card: #141f16;
      --rf-border: rgba(0,200,83,0.15);
      --rf-text: #e8f5e9;
      --rf-muted: #7a9a7e;
      --rf-accent: #69f0ae;
    }

    * { box-sizing: border-box; }

    body {
      background: var(--rf-dark);
      font-family: 'Plus Jakarta Sans', sans-serif;
      color: var(--rf-text);
      min-height: 100vh;
    }

    /* ── Scrollbar ── */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: var(--rf-dark2); }
    ::-webkit-scrollbar-thumb { background: var(--rf-primary-dark); border-radius: 3px; }

    /* ── Navbar ── */
    .rf-navbar {
      background: rgba(10,15,13,0.97);
      backdrop-filter: blur(20px);
      border-bottom: 1px solid var(--rf-border);
      padding: 0.6rem 1.5rem;
      position: sticky;
      top: 0;
      z-index: 1000;
    }

    .rf-logo {
      display: flex;
      align-items: center;
      gap: 10px;
      text-decoration: none;
    }

    .rf-logo-icon {
      width: 38px;
      height: 38px;
      background: linear-gradient(135deg, var(--rf-primary), #00e676);
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 1.2rem;
      box-shadow: 0 0 16px var(--rf-primary-glow);
    }

    .rf-logo-text {
      font-family: 'Space Mono', monospace;
      font-weight: 700;
      font-size: 1.25rem;
      color: #fff;
      letter-spacing: -0.5px;
    }

    .rf-logo-text span { color: var(--rf-primary); }

    .rf-user-pill {
      background: var(--rf-dark3);
      border: 1px solid var(--rf-border);
      border-radius: 50px;
      padding: 6px 14px;
      font-size: 0.85rem;
      color: var(--rf-text);
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .rf-user-dot {
      width: 8px; height: 8px;
      background: var(--rf-primary);
      border-radius: 50%;
      box-shadow: 0 0 6px var(--rf-primary);
      animation: pulse-dot 2s infinite;
    }

    @keyframes pulse-dot {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.4; }
    }

    .btn-logout {
      background: transparent;
      border: 1px solid rgba(255,255,255,0.15);
      color: #fff;
      border-radius: 8px;
      padding: 6px 14px;
      font-size: 0.85rem;
      transition: all 0.2s;
    }
    .btn-logout:hover {
      background: rgba(255,255,255,0.08);
      border-color: rgba(255,255,255,0.3);
      color: #fff;
    }

    /* ── Sidebar ── */
    .rf-sidebar {
      background: var(--rf-dark2);
      border-right: 1px solid var(--rf-border);
      min-height: calc(100vh - 62px);
      padding: 1.5rem 0.75rem;
      width: 220px;
      flex-shrink: 0;
    }

    .rf-sidebar .nav-label {
      font-size: 0.65rem;
      font-weight: 700;
      letter-spacing: 2px;
      text-transform: uppercase;
      color: var(--rf-muted);
      padding: 0 0.75rem;
      margin-bottom: 0.5rem;
      margin-top: 1rem;
    }

    .rf-sidebar .nav-link {
      color: var(--rf-muted);
      border-radius: 10px;
      padding: 10px 14px;
      margin-bottom: 3px;
      font-size: 0.88rem;
      font-weight: 500;
      display: flex;
      align-items: center;
      gap: 10px;
      transition: all 0.2s;
    }

    .rf-sidebar .nav-link i { font-size: 1.1rem; }
    .rf-sidebar .nav-link:hover {
      background: var(--rf-dark3);
      color: var(--rf-text);
    }
    .rf-sidebar .nav-link.active {
      background: var(--rf-primary-glow);
      color: var(--rf-primary);
      border: 1px solid var(--rf-border);
    }

    /* ── Cards ── */
    .rf-card {
      background: var(--rf-card);
      border: 1px solid var(--rf-border);
      border-radius: 16px;
      padding: 1.25rem;
    }

    .rf-stat-card {
      background: var(--rf-card);
      border: 1px solid var(--rf-border);
      border-radius: 16px;
      padding: 1.25rem 1.5rem;
      position: relative;
      overflow: hidden;
      transition: transform 0.2s, box-shadow 0.2s;
    }

    .rf-stat-card:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 32px rgba(0,200,83,0.1);
    }

    .rf-stat-card::before {
      content: '';
      position: absolute;
      top: 0; left: 0; right: 0;
      height: 2px;
      background: linear-gradient(90deg, var(--rf-primary), transparent);
    }

    .rf-stat-icon {
      width: 44px; height: 44px;
      border-radius: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 1.3rem;
      margin-bottom: 1rem;
    }

    .icon-green  { background: rgba(0,200,83,0.12);  color: var(--rf-primary); }
    .icon-blue   { background: rgba(33,150,243,0.12); color: #42a5f5; }
    .icon-orange { background: rgba(255,152,0,0.12);  color: #ffa726; }
    .icon-purple { background: rgba(156,39,176,0.12); color: #ab47bc; }
    .icon-red    { background: rgba(244,67,54,0.12);  color: #ef5350; }
    .icon-teal   { background: rgba(0,188,212,0.12);  color: #26c6da; }

    .rf-stat-label { font-size: 0.78rem; color: var(--rf-muted); font-weight: 500; margin-bottom: 4px; text-transform: uppercase; letter-spacing: 0.5px; }
    .rf-stat-value { font-size: 1.6rem; font-weight: 800; color: var(--rf-text); line-height: 1; }
    .rf-stat-value.green { color: var(--rf-primary); }

    /* ── Tables ── */
    .rf-table { width: 100%; border-collapse: separate; border-spacing: 0 4px; }
    .rf-table thead th {
      font-size: 0.72rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 1px;
      color: var(--rf-muted);
      padding: 10px 14px;
      border-bottom: 1px solid var(--rf-border);
      background: transparent;
    }
    .rf-table tbody tr {
      background: rgba(255,255,255,0.02);
      transition: background 0.15s;
    }
    .rf-table tbody tr:hover { background: rgba(0,200,83,0.05); }
    .rf-table tbody td {
      padding: 12px 14px;
      font-size: 0.875rem;
      color: var(--rf-text);
      border-top: 1px solid rgba(255,255,255,0.04);
      vertical-align: middle;
    }

    /* ── Badges ── */
    .rf-badge {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 10px;
      border-radius: 20px;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.3px;
    }
    .rf-badge::before { content: ''; width: 6px; height: 6px; border-radius: 50%; background: currentColor; opacity: 0.8; }

    .badge-Completed  { background: rgba(0,200,83,0.12);  color: #69f0ae; }
    .badge-Cancelled  { background: rgba(244,67,54,0.12);  color: #ef9a9a; }
    .badge-Requested  { background: rgba(255,152,0,0.12);  color: #ffcc02; }
    .badge-InProgress { background: rgba(33,150,243,0.12); color: #90caf9; }
    .badge-Accepted   { background: rgba(156,39,176,0.12); color: #ce93d8; }

    /* old badge compat */
    .badge-status-Completed  { background: rgba(0,200,83,0.12);  color: #69f0ae; padding:4px 10px; border-radius:20px; font-size:0.72rem; font-weight:700; }
    .badge-status-Cancelled  { background: rgba(244,67,54,0.12);  color: #ef9a9a; padding:4px 10px; border-radius:20px; font-size:0.72rem; font-weight:700; }
    .badge-status-Requested  { background: rgba(255,152,0,0.12);  color: #ffcc02; padding:4px 10px; border-radius:20px; font-size:0.72rem; font-weight:700; }
    .badge-status-InProgress { background: rgba(33,150,243,0.12); color: #90caf9; padding:4px 10px; border-radius:20px; font-size:0.72rem; font-weight:700; }
    .badge-status-Accepted   { background: rgba(156,39,176,0.12); color: #ce93d8; padding:4px 10px; border-radius:20px; font-size:0.72rem; font-weight:700; }

    /* ── Buttons ── */
    .btn-rf-primary {
      background: var(--rf-primary);
      color: #000;
      border: none;
      border-radius: 10px;
      padding: 10px 22px;
      font-weight: 700;
      font-size: 0.9rem;
      transition: all 0.2s;
      box-shadow: 0 4px 14px rgba(0,200,83,0.25);
    }
    .btn-rf-primary:hover {
      background: #00e676;
      color: #000;
      transform: translateY(-1px);
      box-shadow: 0 6px 20px rgba(0,200,83,0.4);
    }

    .btn-rf-danger {
      background: rgba(244,67,54,0.12);
      color: #ef5350;
      border: 1px solid rgba(244,67,54,0.2);
      border-radius: 10px;
      padding: 6px 14px;
      font-weight: 600;
      font-size: 0.82rem;
      transition: all 0.2s;
    }
    .btn-rf-danger:hover { background: rgba(244,67,54,0.2); color: #ef9a9a; }

    .btn-rf-outline {
      background: transparent;
      color: var(--rf-muted);
      border: 1px solid var(--rf-border);
      border-radius: 10px;
      padding: 10px 22px;
      font-weight: 600;
      font-size: 0.9rem;
      transition: all 0.2s;
    }
    .btn-rf-outline:hover { background: var(--rf-dark3); color: var(--rf-text); border-color: rgba(255,255,255,0.2); }

    /* compat aliases */
    .btn-green { background: var(--rf-primary); color: #000; border: none; border-radius: 10px; padding: 10px 22px; font-weight: 700; font-size: 0.9rem; transition: all 0.2s; }
    .btn-green:hover { background: #00e676; color: #000; }

    /* ── Forms ── */
    .form-control, .form-select {
      background: var(--rf-dark3) !important;
      border: 1px solid var(--rf-border) !important;
      color: var(--rf-text) !important;
      border-radius: 10px !important;
      padding: 10px 14px !important;
      font-size: 0.88rem !important;
      transition: border-color 0.2s !important;
    }
    .form-control:focus, .form-select:focus {
      border-color: var(--rf-primary) !important;
      box-shadow: 0 0 0 3px var(--rf-primary-glow) !important;
      outline: none !important;
    }
    .form-control::placeholder { color: var(--rf-muted) !important; }
    .form-label { font-size: 0.82rem; font-weight: 600; color: var(--rf-muted); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 6px; }
    .form-select option { background: var(--rf-dark3); }

    /* ── Section titles ── */
    .rf-section-title {
      font-size: 0.75rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 2px;
      color: var(--rf-muted);
      margin-bottom: 1rem;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .rf-section-title::after {
      content: '';
      flex: 1;
      height: 1px;
      background: var(--rf-border);
    }

    /* ── Page header ── */
    .rf-page-header {
      margin-bottom: 2rem;
    }
    .rf-page-header h4 {
      font-size: 1.4rem;
      font-weight: 800;
      color: #fff;
      margin: 0;
    }
    .rf-role-badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 12px;
      border-radius: 20px;
      font-size: 0.75rem;
      font-weight: 700;
      letter-spacing: 0.5px;
    }
    .role-rider  { background: rgba(0,200,83,0.15);  color: var(--rf-primary); border: 1px solid var(--rf-border); }
    .role-driver { background: rgba(33,150,243,0.15); color: #42a5f5; border: 1px solid rgba(33,150,243,0.2); }
    .role-admin  { background: rgba(244,67,54,0.15);  color: #ef5350; border: 1px solid rgba(244,67,54,0.2); }

    /* ── Alerts ── */
    .alert {
      border-radius: 12px;
      border: 1px solid;
      font-size: 0.875rem;
    }
    .alert-success { background: rgba(0,200,83,0.1); border-color: rgba(0,200,83,0.25); color: #69f0ae; }
    .alert-danger  { background: rgba(244,67,54,0.1); border-color: rgba(244,67,54,0.25); color: #ef9a9a; }
    .alert-warning { background: rgba(255,152,0,0.1); border-color: rgba(255,152,0,0.25); color: #ffcc80; }
    .alert-info    { background: rgba(33,150,243,0.1); border-color: rgba(33,150,243,0.25); color: #90caf9; }
    .btn-close { filter: invert(1) opacity(0.5); }

    /* ── Main layout ── */
    .rf-layout { display: flex; min-height: calc(100vh - 62px); }
    .rf-main { flex: 1; padding: 2rem; overflow-x: hidden; }

    /* ── Animations ── */
    @keyframes fadeInUp {
      from { opacity: 0; transform: translateY(16px); }
      to   { opacity: 1; transform: translateY(0); }
    }
    .rf-animate { animation: fadeInUp 0.4s ease both; }
    .rf-animate:nth-child(1) { animation-delay: 0.05s; }
    .rf-animate:nth-child(2) { animation-delay: 0.10s; }
    .rf-animate:nth-child(3) { animation-delay: 0.15s; }
    .rf-animate:nth-child(4) { animation-delay: 0.20s; }
    .rf-animate:nth-child(5) { animation-delay: 0.25s; }

    /* ── Empty state ── */
    .rf-empty { text-align: center; padding: 2.5rem; color: var(--rf-muted); }
    .rf-empty i { font-size: 2.5rem; margin-bottom: 0.75rem; display: block; opacity: 0.4; }

    /* ── Glow line ── */
    .rf-glow-line {
      height: 1px;
      background: linear-gradient(90deg, transparent, var(--rf-primary), transparent);
      margin: 1.5rem 0;
      opacity: 0.4;
    }
  </style>
</head>
<body>

<!-- ── Navbar ── -->
<nav class="rf-navbar d-flex align-items-center justify-content-between">
  <a class="rf-logo" href="/">
    <div class="rf-logo-icon">🚗</div>
    <span class="rf-logo-text">Ride<span>Flow</span></span>
  </a>
  <div class="d-flex align-items-center gap-3">
    {% if session.get('user_id') %}
      <div class="rf-user-pill">
        <div class="rf-user-dot"></div>
        <span>{{ session.get('name') }}</span>
      </div>
      <a href="/logout" class="btn-logout">Sign out</a>
    {% endif %}
  </div>
</nav>

{% with msgs = get_flashed_messages(with_categories=true) %}
  {% if msgs %}
  <div style="padding:0.75rem 1.5rem 0">
    {% for cat,msg in msgs %}
      <div class="alert alert-{{ cat }} alert-dismissible" role="alert">
        {{ msg }}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>
      </div>
    {% endfor %}
  </div>
  {% endif %}
{% endwith %}

{% block body %}{% endblock %}

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
</body></html>
"""

# ──────────────────────────────────────────────────────────────
# LOGIN
# ──────────────────────────────────────────────────────────────
LOGIN_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div style="min-height:calc(100vh - 62px);display:flex;align-items:center;justify-content:center;padding:2rem;background:radial-gradient(ellipse at 60% 0%, rgba(0,200,83,0.07) 0%, transparent 60%)">
  <div style="width:100%;max-width:420px">

    <!-- Logo area -->
    <div class="text-center mb-4">
      <div style="width:64px;height:64px;background:linear-gradient(135deg,#00c853,#00e676);border-radius:18px;display:inline-flex;align-items:center;justify-content:center;font-size:2rem;margin-bottom:1rem;box-shadow:0 0 32px rgba(0,200,83,0.3)">🚗</div>
      <div style="font-family:'Space Mono',monospace;font-size:1.6rem;font-weight:700;color:#fff">Ride<span style="color:#00c853">Flow</span></div>
      <div style="color:#7a9a7e;font-size:0.85rem;margin-top:4px">Pakistan's Smart Ride Platform 🇵🇰</div>
    </div>

    <!-- Card -->
    <div style="background:#141f16;border:1px solid rgba(0,200,83,0.15);border-radius:20px;padding:2rem">
      <div style="font-size:1.1rem;font-weight:700;color:#fff;margin-bottom:1.5rem">Welcome back 👋</div>
      <form method="POST">
        <div class="mb-3">
          <label class="form-label">📧 Email Address</label>
          <input type="email" name="email" class="form-control" required placeholder="you@rideflow.pk">
        </div>
        <div class="mb-4">
          <label class="form-label">🔒 Password</label>
          <input type="password" name="password" class="form-control" required placeholder="••••••••">
        </div>
        <button class="btn-rf-primary w-100" type="submit" style="border-radius:10px;padding:12px;font-size:0.95rem">
          🚀 Sign In
        </button>
      </form>
      <div class="rf-glow-line"></div>
      <div style="font-size:0.78rem;color:#7a9a7e;text-align:center;line-height:1.8">
        <div style="margin-bottom:4px;color:#4a6a4e">Demo Credentials</div>
        👑 Admin: admin@rideflow.pk / admin123<br>
        🧑 Rider: ahmed@rideflow.pk / pass123<br>
        🚘 Driver: bilal@rideflow.pk / pass123
      </div>
    </div>

    <div style="text-align:center;margin-top:1.5rem;color:#4a6a4e;font-size:0.78rem">
      Powered by Aiven Cloud ☁️ &nbsp;·&nbsp; Flask + MySQL
    </div>
  </div>
</div>
{% endblock %}
""")

@app.route("/", methods=["GET","POST"])
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        pwd   = request.form["password"]
        user  = query(
            "SELECT u.user_id, u.full_name, u.role, u.account_status "
            "FROM USER u "
            "WHERE u.email=%s AND u.password_hash=SHA2(%s,256) LIMIT 1",
            (email, pwd), one=True
        )
        if not user:
            flash("Invalid email or password.", "danger")
        elif user["account_status"] != "Active":
            flash(f"Account is {user['account_status']}. Contact admin.", "warning")
        else:
            session["user_id"] = user["user_id"]
            session["name"]    = user["full_name"]
            session["role"]    = user["role"]
            return redirect(url_for("dashboard"))
    return render_template_string(LOGIN_TPL, title="Login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required()
def dashboard():
    role = session["role"]
    if role == "Rider":   return redirect(url_for("rider_dashboard"))
    if role == "Driver":  return redirect(url_for("driver_dashboard"))
    if role in ("Admin","SuperAdmin"): return redirect(url_for("admin_dashboard"))
    flash("Unknown role.", "danger")
    return redirect(url_for("login"))


# ──────────────────────────────────────────────────────────────
# RIDER DASHBOARD
# ──────────────────────────────────────────────────────────────
RIDER_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="rf-layout">
  <!-- Sidebar -->
  <div class="rf-sidebar">
    <div class="rf-section-title" style="font-size:0.6rem;padding:0 0.5rem">Rider Menu</div>
    <ul class="nav flex-column">
      <li><a class="nav-link active" href="/rider">🏠 Dashboard</a></li>
      <li><a class="nav-link" href="/rider/book">➕ Book Ride</a></li>
      <li><a class="nav-link" href="/rider/history">🕐 My Rides</a></li>
      <li><a class="nav-link" href="/rider/wallet">💰 Wallet</a></li>
    </ul>
  </div>

  <!-- Main -->
  <div class="rf-main">
    <div class="rf-page-header d-flex align-items-center gap-3">
      <div>
        <h4>Welcome back, {{ session.name }} 👋</h4>
        <div style="color:#7a9a7e;font-size:0.85rem;margin-top:2px">Here's your ride overview</div>
      </div>
      <span class="rf-role-badge role-rider ms-auto">🧑 Rider</span>
    </div>

    <!-- Stats -->
    <div class="row g-3 mb-4">
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-green">🚗</div>
          <div class="rf-stat-label">Total Rides</div>
          <div class="rf-stat-value">{{ rider.total_rides }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-teal">💳</div>
          <div class="rf-stat-label">Wallet Balance</div>
          <div class="rf-stat-value green">PKR {{ "%.0f"|format(rider.wallet_balance) }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-orange">⭐</div>
          <div class="rf-stat-label">My Rating</div>
          <div class="rf-stat-value">{{ rider.avg_rating or '—' }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-purple">📍</div>
          <div class="rf-stat-label">Active Ride</div>
          <div class="rf-stat-value" style="font-size:1.1rem">{{ active_ride.ride_status if active_ride else 'None' }}</div>
        </div>
      </div>
    </div>

    <!-- Quick action -->
    <div class="rf-card mb-4 d-flex align-items-center justify-content-between" style="background:linear-gradient(135deg,rgba(0,200,83,0.1),rgba(0,200,83,0.03))">
      <div>
        <div style="font-weight:700;color:#fff;font-size:1rem">Ready for a ride? 🚀</div>
        <div style="color:#7a9a7e;font-size:0.82rem;margin-top:2px">Book instantly — Economy, Premium or Bike</div>
      </div>
      <a href="/rider/book" class="btn-rf-primary" style="white-space:nowrap;text-decoration:none;padding:10px 20px">+ Book Now</a>
    </div>

    <!-- Recent rides -->
    <div class="rf-card rf-animate">
      <div class="rf-section-title">🕐 Recent Rides</div>
      <div class="table-responsive">
        <table class="rf-table">
          <thead><tr>
            <th>#</th><th>From</th><th>To</th><th>City</th>
            <th>Fare</th><th>Status</th><th>Date</th>
          </tr></thead>
          <tbody>
            {% for r in rides %}
            <tr>
              <td style="color:#7a9a7e;font-size:0.8rem">#{{ r.ride_id }}</td>
              <td>📍 {{ r.pickup_loc }}</td>
              <td>🏁 {{ r.dropoff_loc }}</td>
              <td>🏙️ {{ r.city }}</td>
              <td style="color:#00c853;font-weight:600">{{ 'PKR %.0f'|format(r.fare) if r.fare else '—' }}</td>
              <td><span class="badge-status-{{ r.ride_status }} rf-badge">{{ r.ride_status }}</span></td>
              <td style="color:#7a9a7e;font-size:0.82rem">{{ r.created_at.strftime('%d %b %Y') if r.created_at else '' }}</td>
            </tr>
            {% else %}
            <tr><td colspan="7"><div class="rf-empty"><i class="bi bi-car-front"></i>No rides yet — book your first!</div></td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>
{% endblock %}
""")

@app.route("/rider")
@login_required(roles=["Rider"])
def rider_dashboard():
    uid   = session["user_id"]
    rider = query("SELECT * FROM RIDER WHERE rider_id=%s", (uid,), one=True)
    rides = query(
        "SELECT ride_id,pickup_loc,dropoff_loc,city,fare,ride_status,created_at "
        "FROM RIDE WHERE rider_id=%s ORDER BY created_at DESC LIMIT 10", (uid,)
    )
    active_ride = query(
        "SELECT * FROM RIDE WHERE rider_id=%s AND ride_status NOT IN "
        "('Completed','Cancelled') ORDER BY created_at DESC LIMIT 1", (uid,), one=True
    )
    return render_template_string(RIDER_TPL, title="Rider Dashboard",
                                  rider=rider, rides=rides, active_ride=active_ride)

BOOK_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div style="min-height:calc(100vh - 62px);display:flex;align-items:center;justify-content:center;padding:2rem">
  <div style="width:100%;max-width:520px">
    <div style="margin-bottom:1.5rem">
      <div style="font-size:1.4rem;font-weight:800;color:#fff">Book a Ride 🚗</div>
      <div style="color:#7a9a7e;font-size:0.85rem;margin-top:3px">Fill in your trip details below</div>
    </div>
    <div class="rf-card">
      <form method="POST">
        <div class="mb-3">
          <label class="form-label">📍 Pickup Location</label>
          <input type="text" name="pickup" class="form-control" required placeholder="e.g. Saddar Rawalpindi">
        </div>
        <div class="mb-3">
          <label class="form-label">🏁 Drop-off Location</label>
          <input type="text" name="dropoff" class="form-control" required placeholder="e.g. Bahria Town">
        </div>
        <div class="row g-3 mb-3">
          <div class="col-6">
            <label class="form-label">🏙️ City</label>
            <select name="city" class="form-select">
              <option>Rawalpindi</option><option>Islamabad</option>
              <option>Lahore</option><option>Karachi</option>
            </select>
          </div>
          <div class="col-6">
            <label class="form-label">🚙 Vehicle Type</label>
            <select name="vehicle_type" class="form-select">
              <option>Economy</option><option>Premium</option><option>Bike</option>
            </select>
          </div>
        </div>
        <div class="mb-3">
          <label class="form-label">🕐 Schedule (optional)</label>
          <input type="datetime-local" name="scheduled_at" class="form-control">
        </div>
        <div class="mb-4">
          <label class="form-label">🎟️ Promo Code (optional)</label>
          <input type="text" name="promo_code" class="form-control" placeholder="e.g. WELCOME20">
        </div>
        <div class="rf-glow-line"></div>

        <!-- Fare info -->
        <div style="background:rgba(0,200,83,0.06);border:1px solid rgba(0,200,83,0.12);border-radius:10px;padding:0.85rem 1rem;margin-bottom:1rem;font-size:0.82rem;color:#7a9a7e">
          💡 Economy from <strong style="color:#00c853">PKR 50</strong> base + PKR 25/km &nbsp;·&nbsp;
             Premium from <strong style="color:#00c853">PKR 100</strong> base + PKR 45/km &nbsp;·&nbsp;
             Bike from <strong style="color:#00c853">PKR 30</strong> base + PKR 15/km
        </div>

        <button class="btn-rf-primary w-100" type="submit" style="border-radius:10px;padding:13px;font-size:0.95rem;display:block;text-align:center">🚀 Request Ride</button>
        <a href="/rider" class="btn-rf-outline w-100 mt-2" style="display:block;text-align:center;text-decoration:none;padding:11px">← Back to Dashboard</a>
      </form>
    </div>
  </div>
</div>
{% endblock %}
""")

@app.route("/rider/book", methods=["GET","POST"])
@login_required(roles=["Rider"])
def rider_book():
    if request.method == "POST":
        uid  = session["user_id"]
        pku  = request.form["pickup"]
        drp  = request.form["dropoff"]
        city = request.form["city"]
        vtyp = request.form["vehicle_type"]
        sch  = request.form.get("scheduled_at") or None

        fr = query("SELECT fare_rule_id FROM FARE_RULE WHERE vehicle_type=%s LIMIT 1",
                   (vtyp,), one=True)
        fare_rule_id = fr["fare_rule_id"] if fr else None

        db  = get_db()
        cur = db.cursor()
        cur.execute(
            "INSERT INTO RIDE (rider_id,pickup_loc,dropoff_loc,city,"
            "ride_status,fare_rule_id,scheduled_at) VALUES (%s,%s,%s,%s,'Requested',%s,%s)",
            (uid, pku, drp, city, fare_rule_id, sch)
        )
        db.commit()
        flash("Ride requested! Searching for a driver…", "success")
        return redirect(url_for("rider_dashboard"))
    return render_template_string(BOOK_TPL, title="Book Ride")

@app.route("/rider/history")
@login_required(roles=["Rider"])
def rider_history():
    uid   = session["user_id"]
    rides = query(
        "SELECT r.ride_id, r.pickup_loc, r.dropoff_loc, r.city, r.ride_status, "
        "r.fare, r.distance_km, r.duration_min, r.created_at, "
        "IFNULL(u.full_name,'N/A') AS driver_name, "
        "IFNULL(CONCAT(v.make,' ',v.model),'') AS vehicle, "
        "IFNULL(p.pay_method,'—') AS pay_method, "
        "IFNULL(p.pay_status,'—') AS pay_status "
        "FROM RIDE r "
        "LEFT JOIN DRIVER d ON d.driver_id=r.driver_id "
        "LEFT JOIN USER u ON u.user_id=d.driver_id "
        "LEFT JOIN VEHICLE v ON v.vehicle_id=r.vehicle_id "
        "LEFT JOIN PAYMENT p ON p.ride_id=r.ride_id "
        "WHERE r.rider_id=%s ORDER BY r.created_at DESC", (uid,))
    HISTORY_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4">
  <h5 class="fw-bold mb-3">My Ride History</h5>
  <div class="table-responsive card p-3 shadow">
    <table class="table table-hover table-sm">
      <thead><tr>
        <th>#</th><th>From</th><th>To</th><th>City</th><th>Driver</th>
        <th>Vehicle</th><th>Fare</th><th>Status</th><th>Pay</th><th>Date</th>
      </tr></thead>
      <tbody>
        {% for r in rides %}
        <tr>
          <td>{{ r.ride_id }}</td>
          <td>{{ r.pickup_loc }}</td><td>{{ r.dropoff_loc }}</td>
          <td>{{ r.city }}</td><td>{{ r.driver_name }}</td>
          <td>{{ r.vehicle }}</td>
          <td>{{ 'PKR %.0f'|format(r.fare) if r.fare else '—' }}</td>
          <td><span class="badge badge-status-{{ r.ride_status }}">{{ r.ride_status }}</span></td>
          <td>{{ r.pay_status }}</td>
          <td>{{ r.created_at.strftime('%d %b %Y') if r.created_at else '' }}</td>
        </tr>
        {% else %}
        <tr><td colspan="10" class="text-center text-muted">No rides yet.</td></tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
  <a href="/rider" class="btn btn-outline-secondary mt-3">Back</a>
</div>
{% endblock %}
""")
    return render_template_string(HISTORY_TPL, title="My Rides", rides=rides)

@app.route("/rider/wallet", methods=["GET","POST"])
@login_required(roles=["Rider"])
def rider_wallet():
    uid   = session["user_id"]
    rider = query("SELECT * FROM RIDER WHERE rider_id=%s", (uid,), one=True)
    if request.method == "POST":
        amount = float(request.form.get("amount", 0))
        if amount > 0:
            query("UPDATE RIDER SET wallet_balance=wallet_balance+%s WHERE rider_id=%s",
                  (amount, uid), commit=True)
            flash(f"PKR {amount:.0f} added to wallet.", "success")
            return redirect(url_for("rider_wallet"))
    WALLET_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-5" style="max-width:400px">
  <div class="card p-4 shadow">
    <h5 class="fw-bold mb-3"><i class="bi bi-wallet2 me-2"></i>My Wallet</h5>
    <div class="alert alert-success text-center fs-5 fw-bold">
      PKR {{ "%.0f"|format(rider.wallet_balance) }}
    </div>
    <form method="POST">
      <div class="mb-3">
        <label class="form-label fw-semibold">Top Up Amount (PKR)</label>
        <input type="number" name="amount" class="form-control" min="100" step="100" placeholder="500">
      </div>
      <button class="btn btn-green w-100">Add Funds</button>
      <a href="/rider" class="btn btn-outline-secondary w-100 mt-2">Back</a>
    </form>
  </div>
</div>
{% endblock %}
""")
    return render_template_string(WALLET_TPL, title="Wallet", rider=rider)


# ──────────────────────────────────────────────────────────────
# DRIVER DASHBOARD
# ──────────────────────────────────────────────────────────────
DRIVER_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="rf-layout">
  <div class="rf-sidebar">
    <div class="rf-section-title" style="font-size:0.6rem;padding:0 0.5rem">Driver Menu</div>
    <ul class="nav flex-column">
      <li><a class="nav-link active" href="/driver">🏠 Dashboard</a></li>
      <li><a class="nav-link" href="/driver/rides">📋 Ride Requests</a></li>
      <li><a class="nav-link" href="/driver/earnings">💵 Earnings</a></li>
      <li><a class="nav-link" href="/driver/toggle">🔄 Toggle Status</a></li>
    </ul>
  </div>

  <div class="rf-main">
    <div class="rf-page-header d-flex align-items-center gap-3">
      <div>
        <h4>Welcome, {{ session.name }} 🚘</h4>
        <div style="color:#7a9a7e;font-size:0.85rem;margin-top:2px">Your driver command centre</div>
      </div>
      <span class="rf-role-badge role-driver ms-auto">🚘 Driver</span>
    </div>

    <!-- Stats -->
    <div class="row g-3 mb-4">
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon {% if driver.avail_status == 'Online' %}icon-green{% else %}icon-red{% endif %}">
            {% if driver.avail_status == 'Online' %}🟢{% else %}🔴{% endif %}
          </div>
          <div class="rf-stat-label">Status</div>
          <div class="rf-stat-value" style="font-size:1.1rem;{% if driver.avail_status == 'Online' %}color:#00c853{% else %}color:#ef5350{% endif %}">{{ driver.avail_status }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-blue">🛣️</div>
          <div class="rf-stat-label">Total Trips</div>
          <div class="rf-stat-value">{{ driver.total_trips }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-orange">⭐</div>
          <div class="rf-stat-label">Avg Rating</div>
          <div class="rf-stat-value">{{ driver.avg_rating or '—' }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-3 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-teal">💵</div>
          <div class="rf-stat-label">Pending Payout</div>
          <div class="rf-stat-value green">PKR {{ "%.0f"|format(summary.pending_payout or 0) }}</div>
        </div>
      </div>
    </div>

    <!-- Incoming requests -->
    <div class="rf-card mb-4 rf-animate">
      <div class="rf-section-title">🔔 Incoming Ride Requests</div>
      <div class="table-responsive">
        <table class="rf-table">
          <thead><tr><th>#</th><th>Rider</th><th>From</th><th>To</th><th>City</th><th>Action</th></tr></thead>
          <tbody>
            {% for r in pending %}
            <tr>
              <td style="color:#7a9a7e;font-size:0.8rem">#{{ r.ride_id }}</td>
              <td>🧑 {{ r.rider_name }}</td>
              <td>📍 {{ r.pickup_loc }}</td>
              <td>🏁 {{ r.dropoff_loc }}</td>
              <td>🏙️ {{ r.city }}</td>
              <td>
                <a href="/driver/accept/{{ r.ride_id }}" class="btn-rf-primary" style="padding:6px 14px;font-size:0.8rem;border-radius:8px;text-decoration:none;margin-right:6px">✅ Accept</a>
                <a href="/driver/reject/{{ r.ride_id }}" class="btn-rf-danger" style="text-decoration:none">❌ Reject</a>
              </td>
            </tr>
            {% else %}
            <tr><td colspan="6"><div class="rf-empty"><i class="bi bi-inbox"></i>No pending requests right now</div></td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <!-- Recent trips -->
    <div class="rf-card rf-animate">
      <div class="rf-section-title">🕐 Recent Trips</div>
      <div class="table-responsive">
        <table class="rf-table">
          <thead><tr><th>#</th><th>From</th><th>To</th><th>Fare</th><th>Status</th><th>Date</th></tr></thead>
          <tbody>
            {% for r in recent %}
            <tr>
              <td style="color:#7a9a7e;font-size:0.8rem">#{{ r.ride_id }}</td>
              <td>📍 {{ r.pickup_loc }}</td>
              <td>🏁 {{ r.dropoff_loc }}</td>
              <td style="color:#00c853;font-weight:600">{{ 'PKR %.0f'|format(r.fare) if r.fare else '—' }}</td>
              <td><span class="badge-status-{{ r.ride_status }} rf-badge">{{ r.ride_status }}</span></td>
              <td style="color:#7a9a7e;font-size:0.82rem">{{ r.created_at.strftime('%d %b %Y') if r.created_at else '' }}</td>
            </tr>
            {% else %}
            <tr><td colspan="6"><div class="rf-empty"><i class="bi bi-car-front"></i>No trips yet</div></td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>
{% endblock %}
""")

@app.route("/driver")
@login_required(roles=["Driver"])
def driver_dashboard():
    uid     = session["user_id"]
    driver  = query("SELECT * FROM DRIVER WHERE driver_id=%s", (uid,), one=True)
    summary = query(
        "SELECT d.total_trips, d.avg_rating, d.avail_status, d.verify_status, "
        "COALESCE(SUM(de.net_earn),0) AS lifetime_earnings, "
        "COALESCE(SUM(CASE WHEN de.payout_status='Pending' THEN de.net_earn ELSE 0 END),0) AS pending_payout "
        "FROM DRIVER d LEFT JOIN DRIVER_EARNINGS de ON de.driver_id=d.driver_id "
        "WHERE d.driver_id=%s GROUP BY d.driver_id,d.total_trips,d.avg_rating,d.avail_status,d.verify_status",
        (uid,), one=True) or {}
    pending = query(
        "SELECT r.ride_id, r.pickup_loc, r.dropoff_loc, r.city, u.full_name AS rider_name "
        "FROM RIDE r JOIN USER u ON u.user_id=r.rider_id "
        "WHERE r.ride_status='Requested' AND r.driver_id IS NULL "
        "ORDER BY r.created_at LIMIT 10"
    )
    recent  = query(
        "SELECT ride_id,pickup_loc,dropoff_loc,fare,ride_status,created_at "
        "FROM RIDE WHERE driver_id=%s ORDER BY created_at DESC LIMIT 8", (uid,)
    )
    return render_template_string(DRIVER_TPL, title="Driver Dashboard",
                                  driver=driver, summary=summary,
                                  pending=pending, recent=recent)

@app.route("/driver/accept/<int:ride_id>")
@login_required(roles=["Driver"])
def driver_accept(ride_id):
    uid = session["user_id"]
    veh = query("SELECT vehicle_id FROM VEHICLE WHERE driver_id=%s AND v_verify_status='Verified' LIMIT 1",
                (uid,), one=True)
    if not veh:
        flash("No verified vehicle found.", "danger")
        return redirect(url_for("driver_dashboard"))
    query("UPDATE RIDE SET driver_id=%s, vehicle_id=%s, ride_status='Accepted' "
          "WHERE ride_id=%s AND ride_status='Requested'",
          (uid, veh["vehicle_id"], ride_id), commit=True)
    query("UPDATE DRIVER SET avail_status='OnTrip' WHERE driver_id=%s", (uid,), commit=True)
    flash(f"Ride #{ride_id} accepted!", "success")
    return redirect(url_for("driver_dashboard"))

@app.route("/driver/reject/<int:ride_id>")
@login_required(roles=["Driver"])
def driver_reject(ride_id):
    flash(f"Ride #{ride_id} rejected. Moving to next driver.", "info")
    return redirect(url_for("driver_dashboard"))

@app.route("/driver/toggle")
@login_required(roles=["Driver"])
def driver_toggle():
    uid    = session["user_id"]
    driver = query("SELECT avail_status FROM DRIVER WHERE driver_id=%s", (uid,), one=True)
    new    = "Online" if driver["avail_status"] == "Offline" else "Offline"
    query("UPDATE DRIVER SET avail_status=%s WHERE driver_id=%s", (new, uid), commit=True)
    flash(f"Status changed to {new}.", "success")
    return redirect(url_for("driver_dashboard"))

@app.route("/driver/earnings")
@login_required(roles=["Driver"])
def driver_earnings():
    uid      = session["user_id"]
    earnings = query(
        "SELECT de.earn_id, de.ride_id, de.gross_earn, de.commission_pct, "
        "de.net_earn, de.payout_status, de.period "
        "FROM DRIVER_EARNINGS de WHERE de.driver_id=%s ORDER BY de.earn_id DESC",
        (uid,)
    )
    EARN_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4">
  <h5 class="fw-bold mb-3"><i class="bi bi-currency-dollar me-2"></i>My Earnings</h5>
  <div class="table-responsive card p-3 shadow">
    <table class="table table-sm table-hover">
      <thead><tr>
        <th>#</th><th>Ride</th><th>Period</th><th>Gross</th>
        <th>Commission %</th><th>Net Earn</th><th>Status</th>
      </tr></thead>
      <tbody>
        {% for e in earnings %}
        <tr>
          <td>{{ e.earn_id }}</td>
          <td>{{ e.ride_id or '—' }}</td>
          <td>{{ e.period }}</td>
          <td>PKR {{ "%.0f"|format(e.gross_earn) }}</td>
          <td>{{ e.commission_pct }}%</td>
          <td class="fw-bold text-success">PKR {{ "%.0f"|format(e.net_earn) }}</td>
          <td><span class="badge {{ 'bg-success' if e.payout_status=='Paid' else 'bg-warning text-dark' }}">
              {{ e.payout_status }}</span></td>
        </tr>
        {% else %}
        <tr><td colspan="7" class="text-center text-muted">No earnings yet.</td></tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
  <a href="/driver" class="btn btn-outline-secondary mt-3">Back</a>
</div>
{% endblock %}
""")
    return render_template_string(EARN_TPL, title="My Earnings", earnings=earnings)


# ──────────────────────────────────────────────────────────────
# ADMIN PANEL
# ──────────────────────────────────────────────────────────────
ADMIN_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="rf-layout">
  <div class="rf-sidebar">
    <div class="rf-section-title" style="font-size:0.6rem;padding:0 0.5rem">Admin Menu</div>
    <ul class="nav flex-column">
      <li><a class="nav-link active" href="/admin">🏠 Dashboard</a></li>
      <li><a class="nav-link" href="/admin/users">👥 Users</a></li>
      <li><a class="nav-link" href="/admin/drivers">🚘 Drivers</a></li>
      <li><a class="nav-link" href="/admin/rides">🛣️ All Rides</a></li>
      <li><a class="nav-link" href="/admin/payments">💳 Payments</a></li>
      <li><a class="nav-link" href="/admin/vehicles">🚗 Vehicles</a></li>
      <li><a class="nav-link" href="/admin/fare_rules">📐 Fare Rules</a></li>
      <li><a class="nav-link" href="/admin/reports">📊 Reports</a></li>
    </ul>
  </div>

  <div class="rf-main">
    <div class="rf-page-header d-flex align-items-center gap-3">
      <div>
        <h4>Admin Dashboard 👑</h4>
        <div style="color:#7a9a7e;font-size:0.85rem;margin-top:2px">Platform overview — live from cloud ☁️</div>
      </div>
      <span class="rf-role-badge role-admin ms-auto">👑 Admin</span>
    </div>

    <!-- Stats row 1 -->
    <div class="row g-3 mb-3">
      <div class="col-sm-6 col-lg-2 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-green">👥</div>
          <div class="rf-stat-label">Active Users</div>
          <div class="rf-stat-value">{{ s.active_users }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-2 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-blue">✅</div>
          <div class="rf-stat-label">Verified Drivers</div>
          <div class="rf-stat-value">{{ s.verified_drivers }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-2 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-teal">🛣️</div>
          <div class="rf-stat-label">Completed Rides</div>
          <div class="rf-stat-value">{{ s.total_completed }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-2 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-orange">⏳</div>
          <div class="rf-stat-label">Pending Rides</div>
          <div class="rf-stat-value" style="color:#ffa726">{{ s.pending_rides }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-2 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-green">💰</div>
          <div class="rf-stat-label">Total Revenue</div>
          <div class="rf-stat-value green" style="font-size:1.1rem">PKR {{ "%.0f"|format(s.total_revenue or 0) }}</div>
        </div>
      </div>
      <div class="col-sm-6 col-lg-2 rf-animate">
        <div class="rf-stat-card">
          <div class="rf-stat-icon icon-red">↩️</div>
          <div class="rf-stat-label">Refunds</div>
          <div class="rf-stat-value" style="color:#ef5350;font-size:1.1rem">PKR {{ "%.0f"|format(s.total_refunds or 0) }}</div>
        </div>
      </div>
    </div>

    <div class="row g-3">
      <!-- Revenue by City -->
      <div class="col-lg-6 rf-animate">
        <div class="rf-card">
          <div class="rf-section-title">🏙️ Revenue by City</div>
          <table class="rf-table">
            <thead><tr><th>City</th><th>Rides</th><th>Gross</th><th>Discounts</th><th>Net</th><th>Avg Fare</th></tr></thead>
            <tbody>
              {% for c in revenue_by_city %}
              <tr>
                <td>🏙️ {{ c.city }}</td>
                <td>{{ c.total_rides }}</td>
                <td style="color:#fff">PKR {{ "%.0f"|format(c.gross_revenue) }}</td>
                <td style="color:#ffa726">PKR {{ "%.0f"|format(c.total_discounts) }}</td>
                <td style="color:#00c853;font-weight:700">PKR {{ "%.0f"|format(c.net_revenue) }}</td>
                <td style="color:#7a9a7e">PKR {{ "%.0f"|format(c.avg_fare) }}</td>
              </tr>
              {% else %}
              <tr><td colspan="6"><div class="rf-empty">No revenue data</div></td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>

      <!-- Top Drivers -->
      <div class="col-lg-6 rf-animate">
        <div class="rf-card">
          <div class="rf-section-title">🏆 Top-Rated Drivers</div>
          <table class="rf-table">
            <thead><tr><th>Rank</th><th>Name</th><th>Rating</th><th>Trips</th><th>Status</th></tr></thead>
            <tbody>
              {% for d in top_drivers %}
              <tr>
                <td style="color:#ffa726;font-weight:700">#{{ d.rank }}</td>
                <td>🚘 {{ d.full_name }}</td>
                <td style="color:#ffa726">⭐ {{ d.avg_rating }}</td>
                <td>{{ d.total_trips }}</td>
                <td><span class="rf-badge {% if d.avail_status == 'Online' %}badge-Completed{% else %}badge-Cancelled{% endif %}">{{ d.avail_status }}</span></td>
              </tr>
              {% else %}
              <tr><td colspan="5"><div class="rf-empty">No top drivers yet</div></td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </div>

  </div>
</div>
{% endblock %}
""")
@app.route("/admin")
@login_required(roles=["Admin","SuperAdmin"])
def admin_dashboard():
    s = query(
        "SELECT "
        "(SELECT COUNT(*) FROM USER WHERE account_status='Active') AS active_users, "
        "(SELECT COUNT(*) FROM DRIVER WHERE verify_status='Verified') AS verified_drivers, "
        "(SELECT COUNT(*) FROM RIDE WHERE ride_status='Completed') AS total_completed, "
        "(SELECT COUNT(*) FROM RIDE WHERE ride_status='Requested') AS pending_rides, "
        "(SELECT COALESCE(SUM(amount),0) FROM PAYMENT WHERE pay_status='Paid') AS total_revenue, "
        "(SELECT COALESCE(SUM(amount),0) FROM PAYMENT WHERE pay_status='Refunded') AS total_refunds",
        one=True) or {}
    rev         = query("SELECT * FROM RevenueByCity ORDER BY net_revenue DESC")
    top_drivers = query("SELECT * FROM DriverLeaderboardView LIMIT 10")
    return render_template_string(ADMIN_TPL, title="Admin Dashboard",
                                  s=s, rev=rev, top_drivers=top_drivers)

@app.route("/admin/users")
@login_required(roles=["Admin","SuperAdmin"])
def admin_users():
    users = query(
        "SELECT u.user_id, u.full_name, u.email, u.phone, u.role, u.account_status, u.registration_date "
        "FROM USER u ORDER BY u.registration_date DESC"
    )
    USERS_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4">
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h5 class="fw-bold">Manage Users</h5>
    <a href="/admin" class="btn btn-outline-secondary btn-sm">Back</a>
  </div>
  <div class="card p-3 shadow table-responsive">
    <table class="table table-hover table-sm">
      <thead><tr><th>#</th><th>Name</th><th>Email</th><th>Phone</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>
        {% for u in users %}
        <tr>
          <td>{{ u.user_id }}</td>
          <td>{{ u.full_name }}</td>
          <td>{{ u.email }}</td>
          <td>{{ u.phone }}</td>
          <td><span class="badge bg-secondary">{{ u.role }}</span></td>
          <td><span class="badge {{ 'bg-success' if u.account_status=='Active' else 'bg-danger' }}">{{ u.account_status }}</span></td>
          <td>
            {% if u.account_status == 'Active' %}
              <a href="/admin/suspend/{{ u.user_id }}" class="btn btn-sm btn-warning btn-sm" onclick="return confirm('Suspend?')">Suspend</a>
            {% else %}
              <a href="/admin/activate/{{ u.user_id }}" class="btn btn-sm btn-success btn-sm">Activate</a>
            {% endif %}
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
{% endblock %}
""")
    return render_template_string(USERS_TPL, title="Users", users=users)

@app.route("/admin/suspend/<int:uid>")
@login_required(roles=["Admin","SuperAdmin"])
def admin_suspend(uid):
    query("UPDATE USER SET account_status='Suspended' WHERE user_id=%s", (uid,), commit=True)
    flash("User suspended.", "warning")
    return redirect(url_for("admin_users"))

@app.route("/admin/activate/<int:uid>")
@login_required(roles=["Admin","SuperAdmin"])
def admin_activate(uid):
    query("UPDATE USER SET account_status='Active' WHERE user_id=%s", (uid,), commit=True)
    flash("User activated.", "success")
    return redirect(url_for("admin_users"))

@app.route("/admin/rides")
@login_required(roles=["Admin","SuperAdmin"])
def admin_rides():
    rides = query(
        "SELECT r.ride_id, ru.full_name AS rider, r.city, r.pickup_loc, r.dropoff_loc, "
        "r.ride_status, r.fare, r.created_at "
        "FROM RIDE r JOIN USER ru ON ru.user_id=r.rider_id "
        "ORDER BY r.created_at DESC LIMIT 50"
    )
    RIDES_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4">
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h5 class="fw-bold">All Rides</h5>
    <a href="/admin" class="btn btn-outline-secondary btn-sm">Back</a>
  </div>
  <div class="card p-3 shadow table-responsive">
    <table class="table table-hover table-sm">
      <thead><tr><th>#</th><th>Rider</th><th>City</th><th>From</th><th>To</th><th>Fare</th><th>Status</th><th>Date</th></tr></thead>
      <tbody>
        {% for r in rides %}
        <tr>
          <td>{{ r.ride_id }}</td><td>{{ r.rider }}</td><td>{{ r.city }}</td>
          <td>{{ r.pickup_loc }}</td><td>{{ r.dropoff_loc }}</td>
          <td>{{ 'PKR %.0f'|format(r.fare) if r.fare else '—' }}</td>
          <td><span class="badge badge-status-{{ r.ride_status }}">{{ r.ride_status }}</span></td>
          <td>{{ r.created_at.strftime('%d %b %Y') if r.created_at else '' }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
{% endblock %}
""")
    return render_template_string(RIDES_TPL, title="All Rides", rides=rides)

@app.route("/admin/vehicles")
@login_required(roles=["Admin","SuperAdmin"])
def admin_vehicles():
    vehicles = query(
        "SELECT v.vehicle_id, u.full_name AS driver, v.make, v.model, v.year, "
        "v.color, v.license_plate, v.vehicle_type, v.v_verify_status "
        "FROM VEHICLE v JOIN DRIVER d ON d.driver_id=v.driver_id "
        "JOIN USER u ON u.user_id=d.driver_id ORDER BY v.vehicle_id DESC"
    )
    VEH_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4">
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h5 class="fw-bold">Manage Vehicles</h5>
    <a href="/admin" class="btn btn-outline-secondary btn-sm">Back</a>
  </div>
  <div class="card p-3 shadow table-responsive">
    <table class="table table-hover table-sm">
      <thead><tr><th>#</th><th>Driver</th><th>Make</th><th>Model</th><th>Year</th>
        <th>Plate</th><th>Type</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>
        {% for v in vehicles %}
        <tr>
          <td>{{ v.vehicle_id }}</td><td>{{ v.driver }}</td>
          <td>{{ v.make }}</td><td>{{ v.model }}</td><td>{{ v.year }}</td>
          <td>{{ v.license_plate }}</td><td>{{ v.vehicle_type }}</td>
          <td><span class="badge {{ 'bg-success' if v.v_verify_status=='Verified' else 'bg-warning text-dark' }}">{{ v.v_verify_status }}</span></td>
          <td>
            {% if v.v_verify_status != 'Verified' %}
            <a href="/admin/verify_vehicle/{{ v.vehicle_id }}" class="btn btn-sm btn-green">Verify</a>
            {% endif %}
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
{% endblock %}
""")
    return render_template_string(VEH_TPL, title="Vehicles", vehicles=vehicles)

@app.route("/admin/verify_vehicle/<int:vid>")
@login_required(roles=["Admin","SuperAdmin"])
def admin_verify_vehicle(vid):
    query("UPDATE VEHICLE SET v_verify_status='Verified' WHERE vehicle_id=%s", (vid,), commit=True)
    flash("Vehicle verified.", "success")
    return redirect(url_for("admin_vehicles"))

@app.route("/admin/fare_rules", methods=["GET","POST"])
@login_required(roles=["Admin","SuperAdmin"])
def admin_fare_rules():
    if request.method == "POST":
        vtype   = request.form["vehicle_type"]
        base    = request.form["base_rate"]
        per_km  = request.form["per_km_rate"]
        per_min = request.form["per_min_rate"]
        surge   = request.form["surge_mult"]
        query(
            "INSERT INTO FARE_RULE (vehicle_type,base_rate,per_km_rate,per_min_rate,surge_mult) "
            "VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
            "base_rate=%s, per_km_rate=%s, per_min_rate=%s, surge_mult=%s",
            (vtype, base, per_km, per_min, surge,
             base, per_km, per_min, surge), commit=True
        )
        flash("Fare rule saved.", "success")
    rules = query("SELECT * FROM FARE_RULE ORDER BY fare_rule_id")
    FR_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4" style="max-width:800px">
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h5 class="fw-bold">Configure Fare Rules</h5>
    <a href="/admin" class="btn btn-outline-secondary btn-sm">Back</a>
  </div>
  <div class="card p-3 shadow mb-4">
    <form method="POST">
      <div class="row g-2">
        <div class="col-md-2">
          <label class="form-label fw-semibold small">Vehicle Type</label>
          <select name="vehicle_type" class="form-select form-select-sm">
            <option>Economy</option><option>Premium</option><option>Bike</option>
          </select>
        </div>
        <div class="col-md-2"><label class="form-label fw-semibold small">Base Rate</label>
          <input name="base_rate"    class="form-control form-control-sm" type="number" step="0.01" required></div>
        <div class="col-md-2"><label class="form-label fw-semibold small">Per KM Rate</label>
          <input name="per_km_rate"  class="form-control form-control-sm" type="number" step="0.01" required></div>
        <div class="col-md-2"><label class="form-label fw-semibold small">Per Min Rate</label>
          <input name="per_min_rate" class="form-control form-control-sm" type="number" step="0.01" required></div>
        <div class="col-md-2"><label class="form-label fw-semibold small">Surge Mult</label>
          <input name="surge_mult"   class="form-control form-control-sm" type="number" step="0.01" value="1.00" required></div>
        <div class="col-md-2 d-flex align-items-end">
          <button class="btn btn-green btn-sm w-100">Save Rule</button>
        </div>
      </div>
    </form>
  </div>
  <div class="card p-3 shadow table-responsive">
    <table class="table table-sm">
      <thead><tr><th>Type</th><th>Base</th><th>Per KM</th><th>Per Min</th><th>Surge</th></tr></thead>
      <tbody>
        {% for r in rules %}
        <tr>
          <td class="fw-semibold">{{ r.vehicle_type }}</td>
          <td>PKR {{ r.base_rate }}</td>
          <td>PKR {{ r.per_km_rate }}</td>
          <td>PKR {{ r.per_min_rate }}</td>
          <td>{{ r.surge_mult }}×</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
{% endblock %}
""")
    return render_template_string(FR_TPL, title="Fare Rules", rules=rules)

@app.route("/admin/payments")
@login_required(roles=["Admin","SuperAdmin"])
def admin_payments():
    payments = query(
        "SELECT p.payment_id, u.full_name AS rider, r.city, p.amount, "
        "p.pay_method, p.pay_status, p.promo_discount, p.txn_date "
        "FROM PAYMENT p JOIN USER u ON u.user_id=p.rider_id "
        "JOIN RIDE r ON r.ride_id=p.ride_id ORDER BY p.txn_date DESC LIMIT 50"
    )
    PAY_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4">
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h5 class="fw-bold">All Payments</h5>
    <a href="/admin" class="btn btn-outline-secondary btn-sm">Back</a>
  </div>
  <div class="card p-3 shadow table-responsive">
    <table class="table table-sm table-hover">
      <thead><tr><th>#</th><th>Rider</th><th>City</th><th>Amount</th>
        <th>Method</th><th>Discount</th><th>Status</th><th>Date</th></tr></thead>
      <tbody>
        {% for p in payments %}
        <tr>
          <td>{{ p.payment_id }}</td><td>{{ p.rider }}</td><td>{{ p.city }}</td>
          <td>PKR {{ "%.0f"|format(p.amount) }}</td>
          <td>{{ p.pay_method }}</td>
          <td class="text-danger">PKR {{ "%.0f"|format(p.promo_discount) }}</td>
          <td><span class="badge {{ 'bg-success' if p.pay_status=='Paid' else 'bg-warning text-dark' }}">{{ p.pay_status }}</span></td>
          <td>{{ p.txn_date.strftime('%d %b %Y') if p.txn_date else '' }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
{% endblock %}
""")
    return render_template_string(PAY_TPL, title="Payments", payments=payments)

@app.route("/admin/reports")
@login_required(roles=["Admin","SuperAdmin"])
def admin_reports():
    city_rev  = query("SELECT * FROM RevenueByCity")
    pay_meth  = query(
        "SELECT pay_method, COUNT(*) AS cnt, SUM(amount) AS total "
        "FROM PAYMENT WHERE pay_status='Paid' GROUP BY pay_method"
    )
    driver_report = query(
        "SELECT u.full_name, COUNT(r.ride_id) AS trips, "
        "COALESCE(SUM(r.fare),0) AS total_fare, d.avg_rating "
        "FROM DRIVER d JOIN USER u ON u.user_id=d.driver_id "
        "LEFT JOIN RIDE r ON r.driver_id=d.driver_id AND r.ride_status='Completed' "
        "GROUP BY d.driver_id, u.full_name, d.avg_rating "
        "ORDER BY trips DESC"
    )
    RPT_TPL = BASE.replace("{% block body %}{% endblock %}", """
{% block body %}
<div class="container mt-4">
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h5 class="fw-bold"><i class="bi bi-bar-chart me-2"></i>Analytics & Reports</h5>
    <a href="/admin" class="btn btn-outline-secondary btn-sm">Back</a>
  </div>
  <div class="row g-3">
    <div class="col-md-6">
      <div class="card p-3 shadow">
        <h6 class="fw-bold mb-3">Revenue by City</h6>
        <table class="table table-sm">
          <thead><tr><th>City</th><th>Rides</th><th>Net Revenue</th></tr></thead>
          <tbody>
            {% for r in city_rev %}
            <tr><td>{{ r.city }}</td><td>{{ r.total_rides }}</td>
              <td class="fw-bold text-success">PKR {{ "%.0f"|format(r.net_revenue) }}</td></tr>
            {% else %}<tr><td colspan="3" class="text-center text-muted">No data</td></tr>{% endfor %}
          </tbody>
        </table>
      </div>
    </div>
    <div class="col-md-6">
      <div class="card p-3 shadow">
        <h6 class="fw-bold mb-3">Revenue by Payment Method</h6>
        <table class="table table-sm">
          <thead><tr><th>Method</th><th>Transactions</th><th>Total</th></tr></thead>
          <tbody>
            {% for p in pay_meth %}
            <tr><td>{{ p.pay_method }}</td><td>{{ p.cnt }}</td>
              <td class="fw-bold">PKR {{ "%.0f"|format(p.total) }}</td></tr>
            {% else %}<tr><td colspan="3" class="text-center text-muted">No data</td></tr>{% endfor %}
          </tbody>
        </table>
      </div>
    </div>
    <div class="col-12">
      <div class="card p-3 shadow">
        <h6 class="fw-bold mb-3">Driver Performance Report</h6>
        <table class="table table-sm table-hover">
          <thead><tr><th>Driver</th><th>Trips</th><th>Total Fare</th><th>Avg Rating</th></tr></thead>
          <tbody>
            {% for d in driver_report %}
            <tr>
              <td>{{ d.full_name }}</td>
              <td>{{ d.trips }}</td>
              <td>PKR {{ "%.0f"|format(d.total_fare) }}</td>
              <td>{{ d.avg_rating or '—' }} ⭐</td>
            </tr>
            {% else %}<tr><td colspan="4" class="text-center text-muted">No data</td></tr>{% endfor %}
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>
{% endblock %}
""")
    return render_template_string(RPT_TPL, title="Reports",
                                  city_rev=city_rev, pay_meth=pay_meth,
                                  driver_report=driver_report)

# ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
