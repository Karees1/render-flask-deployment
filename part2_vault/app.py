"""
Credit Card Vault web app (Flask).

Run for development:   python3 app.py            -> http://127.0.0.1:5000
Run over HTTPS locally: python3 run_https.py     -> https://127.0.0.1:5443
Production (Linux):     gunicorn app:app
"""

import hmac
import secrets
import time
from datetime import timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)

import config
import db
import vault
from vault import VaultError

app = Flask(__name__)
app.config.update(
    SECRET_KEY=config.SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,              # JavaScript cannot read the cookie
    SESSION_COOKIE_SAMESITE="Lax",             # not sent on cross-site POSTs
    SESSION_COOKIE_SECURE=config.FORCE_HTTPS,  # only over HTTPS on the hosted site
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
)

# What each role may open (mirrors the GRANTs in schema.sql)
ROLE_NOTES = {
    "admin": [
        ("Staff accounts", "Select, Insert, Update, Delete"),
        ("Customers and cards", "Delete only (erase on request). Cannot read them."),
        ("Views", "Public overview, stored cards, audit trail"),
    ],
    "billing_clerk": [
        ("Customers", "Select, Insert, Update"),
        ("Stored cards", "Select, Insert, Update. Every reveal is logged."),
        ("Invoices", "Select, Insert, Update (charge the stored card)"),
        ("Delete", "Not allowed anywhere"),
    ],
    "auditor": [
        ("Everything", "Read only, through views. No table access."),
        ("Views", "Public overview, invoice details, stored cards, audit trail"),
    ],
}


# ---------------------------------------------------------------------------
# Security plumbing: CSRF, headers, lockout, role checks
# ---------------------------------------------------------------------------
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
            abort(400)


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    if config.FORCE_HTTPS:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


FAILS = {}                 # username -> [failed attempts, time of first one]


def is_locked(username):
    record = FAILS.get(username)
    if record and time.time() - record[1] > 300:
        del FAILS[username]
        return False
    return bool(record and record[0] >= 5)


def record_fail(username):
    if len(FAILS) > 5000:
        FAILS.clear()
    record = FAILS.setdefault(username, [0, time.time()])
    record[0] += 1


def access(*roles):
    """Login required; if roles are given, the user's role must be one of them."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if roles and session["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator


def conn():
    """This request's database connection, opened as the user's role account."""
    if "conn" not in g:
        g.conn = db.connect_as(session["role"])
    return g.conn


@app.teardown_request
def close_conn(_exc):
    connection = g.pop("conn", None)
    if connection is not None:
        connection.close()


def uid():
    return session["user_id"]


def guarded(action, success=None, fail_to="dashboard"):
    """Run action(); show a message for problems the user can fix."""
    try:
        result = action()
        if success:
            flash(success, "ok")
        return result
    except VaultError as err:
        flash(str(err), "error")
        return None


# ---------------------------------------------------------------------------
# Login / logout / home
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    return redirect(url_for("dashboard" if "user_id" in session else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        csrf_token()
        return render_template("login.html")
    username = request.form.get("username", "").strip()[:50]
    password = request.form.get("password", "")
    if is_locked(username):
        flash("Too many failed attempts. Try again in a few minutes.", "error")
        return render_template("login.html"), 429
    login_conn = db.connect_as("login")
    try:
        user = vault.verify_login(login_conn, username, password)
        if user is None:
            record_fail(username)
            known = vault.find_user(login_conn, username)
            vault.audit(login_conn, known["user_id"] if known else None, "LOGIN_FAILED",
                        detail=None if known is None else "wrong password or inactive account")
            login_conn.commit()
            flash("Wrong username or password.", "error")
            return render_template("login.html"), 401
        vault.audit(login_conn, user["user_id"], "LOGIN")
        login_conn.commit()
    finally:
        login_conn.close()
    FAILS.pop(username, None)
    session.clear()                                   # new session after login
    session.permanent = True
    session.update(user_id=user["user_id"], username=user["username"],
                   role=user["role_name"], full_name=user["full_name"])
    csrf_token()
    return redirect(url_for("dashboard"))


@app.post("/logout")
@access()
def logout():
    vault.audit(conn(), uid(), "LOGOUT")
    conn().commit()
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@access()
def dashboard():
    return render_template("dashboard.html", notes=ROLE_NOTES[session["role"]])


@app.route("/overview")
@access()
def overview():
    rows = vault.fetch_view(conn(), "v_public_overview")
    return render_template("table.html", title=vault.VIEW_TITLES["v_public_overview"], rows=rows)


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
@app.route("/customers")
@access("admin", "billing_clerk")
def customers():
    if session["role"] == "admin":
        return render_template("customers_admin.html", rows=vault.list_customer_refs(conn()))
    rows = vault.list_customers(conn())
    vault.audit(conn(), uid(), "VIEW_CUSTOMERS")
    conn().commit()
    return render_template("customers.html", rows=rows)


@app.post("/customers/new")
@access("billing_clerk")
def customer_new():
    f = request.form
    guarded(lambda: vault.add_customer(conn(), uid(), f.get("name"), f.get("email"),
                                       f.get("phone"), f.get("address")),
            "Customer saved (encrypted).")
    return redirect(url_for("customers"))


@app.route("/customers/<int:customer_id>/edit", methods=["GET", "POST"])
@access("billing_clerk")
def customer_edit(customer_id):
    if request.method == "POST":
        f = request.form
        done = guarded(lambda: vault.update_customer(
            conn(), uid(), customer_id, f.get("name"), f.get("email"),
            f.get("phone"), f.get("address")) or True, "Customer updated.")
        return redirect(url_for("customers")) if done else redirect(
            url_for("customer_edit", customer_id=customer_id))
    customer = guarded(lambda: vault.get_customer(conn(), customer_id))
    if customer is None:
        return redirect(url_for("customers"))
    return render_template("customer_edit.html", c=customer)


@app.post("/customers/<int:customer_id>/delete")
@access("admin")
def customer_delete(customer_id):
    guarded(lambda: vault.delete_customer(conn(), uid(), customer_id),
            "Customer and their stored cards erased.")
    return redirect(url_for("customers"))


# ---------------------------------------------------------------------------
# Cards
# ---------------------------------------------------------------------------
@app.route("/cards")
@access("admin", "billing_clerk", "auditor")
def cards():
    rows = vault.fetch_view(conn(), "v_card_summary")
    customers_for_form = vault.list_customers(conn()) if session["role"] == "billing_clerk" else []
    return render_template("cards.html", rows=rows, customers=customers_for_form)


@app.post("/cards/new")
@access("billing_clerk")
def card_new():
    f = request.form
    try:
        customer_id = int(f.get("customer_id", ""))
    except ValueError:
        flash("Pick a customer.", "error")
        return redirect(url_for("cards"))
    guarded(lambda: vault.add_card(conn(), uid(), customer_id, f.get("pan"),
                                   f.get("expiry"), f.get("holder")),
            "Card stored (encrypted).")
    return redirect(url_for("cards"))


@app.post("/cards/<int:card_id>/reveal")
@access("billing_clerk")
def card_reveal(card_id):
    card = guarded(lambda: vault.reveal_card(conn(), uid(), card_id))
    if card is None:
        return redirect(url_for("cards"))
    return render_template("card_reveal.html", card=card)


@app.post("/cards/<int:card_id>/delete")
@access("admin")
def card_delete(card_id):
    guarded(lambda: vault.delete_card(conn(), uid(), card_id), "Card deleted.")
    return redirect(url_for("cards"))


# ---------------------------------------------------------------------------
# Invoices
# ---------------------------------------------------------------------------
@app.route("/invoices")
@access("billing_clerk", "auditor")
def invoices():
    rows = vault.fetch_view(conn(), "v_invoice_details")
    stored_cards = vault.fetch_view(conn(), "v_card_summary") if session["role"] == "billing_clerk" else []
    return render_template("invoices.html", rows=rows, stored_cards=stored_cards)


@app.post("/invoices/new")
@access("billing_clerk")
def invoice_new():
    f = request.form
    try:
        card_id = int(f.get("card_id", ""))
    except ValueError:
        flash("Pick a stored card.", "error")
        return redirect(url_for("invoices"))
    guarded(lambda: vault.create_invoice(conn(), uid(), card_id, f.get("amount"),
                                         f.get("description")), "Invoice created (Pending).")
    return redirect(url_for("invoices"))


@app.post("/invoices/<int:invoice_id>/charge")
@access("billing_clerk")
def invoice_charge(invoice_id):
    result = guarded(lambda: vault.charge_invoice(conn(), uid(), invoice_id))
    if result:
        ok, last4 = result
        flash(f"Charged the stored card ending {last4}: invoice marked Paid." if ok
              else f"Card ending {last4} was declined: invoice marked Failed.",
              "ok" if ok else "error")
    return redirect(url_for("invoices"))


# ---------------------------------------------------------------------------
# Staff accounts and audit trail
# ---------------------------------------------------------------------------
@app.route("/users")
@access("admin")
def users():
    return render_template("users.html", rows=vault.list_users(conn()))


@app.post("/users/new")
@access("admin")
def user_new():
    f = request.form
    guarded(lambda: vault.add_user(conn(), uid(), f.get("username"), f.get("full_name"),
                                   f.get("password", ""), f.get("role")), "Account created.")
    return redirect(url_for("users"))


@app.post("/users/<int:user_id>/toggle")
@access("admin")
def user_toggle(user_id):
    make_active = request.form.get("active") == "1"
    guarded(lambda: vault.set_user_active(conn(), uid(), user_id, make_active),
            "Account updated.")
    return redirect(url_for("users"))


@app.post("/users/<int:user_id>/delete")
@access("admin")
def user_delete(user_id):
    guarded(lambda: vault.delete_user(conn(), uid(), user_id), "Account deleted.")
    return redirect(url_for("users"))


@app.route("/audit")
@access("admin", "auditor")
def audit_page():
    rows = vault.fetch_view(conn(), "v_audit_trail")
    return render_template("table.html", title=vault.VIEW_TITLES["v_audit_trail"], rows=rows)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
@app.errorhandler(400)
def bad_request(_e):
    return render_template("error.html", code=400,
                           message="The form expired or was not valid. Go back and try again."), 400


@app.errorhandler(403)
def forbidden(_e):
    if "user_id" in session:
        try:
            vault.audit(conn(), uid(), "ACCESS_DENIED", detail=request.path[:100])
            conn().commit()
        except Exception:
            pass
    return render_template("error.html", code=403,
                           message="Your role is not allowed to do that."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, message="Page not found."), 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
