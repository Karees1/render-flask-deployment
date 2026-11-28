"""
End-to-end checks for the Credit Card Vault. Run after setup_db.py --seed:

    python3 test_vault.py

It drives the real app (login, roles, forms), then looks at the database itself
to prove the data is encrypted and that MySQL refuses what each role may not do.
"""

import re
import sys
import time
from pathlib import Path

import pymysql

import config
import db
import vault

HERE = Path(__file__).parent
results = []


def check(name, condition, detail=""):
    results.append(bool(condition))
    print(f"{'PASS' if condition else 'FAIL'}  {name}" + (f"   [{detail}]" if detail and not condition else ""))


# ---- demo logins written by setup_db.py --seed ----
creds = {}
for line in (HERE / "demo_credentials.txt").read_text().splitlines():
    parts = line.split()
    if len(parts) >= 2:
        creds[parts[0]] = parts[1]

from app import app                                  # noqa: E402  (after config is ready)
app.config["TESTING"] = False


def csrf_from(response):
    match = re.search(r'name="csrf_token" value="([0-9a-f]+)"', response.get_data(as_text=True))
    return match.group(1) if match else ""


def new_client(username=None, password=None):
    client = app.test_client()
    if username:
        page = client.get("/login")
        resp = client.post("/login", data={"username": username, "password": password,
                                           "csrf_token": csrf_from(page)})
        assert resp.status_code == 302, f"login failed for {username}: {resp.status_code}"
    return client


def post(client, path, **data):
    token = csrf_from(client.get("/dashboard"))
    data["csrf_token"] = token
    return client.post(path, data=data, follow_redirects=True)


def page_text(resp):
    return resp.get_data(as_text=True)


root = db.connect_setup(config.env("DB_SETUP_USER", "root"), config.env("DB_SETUP_PASSWORD", ""))
root.autocommit(True)          # always see rows the app has just committed (no stale snapshot)
with root.cursor() as c:
    c.execute(f"USE `{config.DB_NAME}`")

print("\n--- login and sessions ---")
anon = app.test_client()
page = anon.get("/login")
check("login page loads over GET", page.status_code == 200)
check("POST without CSRF token is rejected (400)",
      anon.post("/login", data={"username": "clerk", "password": "x"}).status_code == 400)
bad = anon.post("/login", data={"username": "clerk", "password": "wrong-password",
                                "csrf_token": csrf_from(page)})
check("wrong password is refused (401)", bad.status_code == 401)
check("protected page redirects to login when signed out",
      anon.get("/customers").status_code == 302 and "/login" in anon.get("/customers").headers["Location"])

lock_client = app.test_client()
statuses = []
for _ in range(6):
    p = lock_client.get("/login")
    statuses.append(lock_client.post("/login", data={"username": "no_such_user_zz", "password": "x",
                                                     "csrf_token": csrf_from(p)}).status_code)
check("6th failed attempt is locked out (429)", statuses[-1] == 429, str(statuses))

clients = {r: new_client(u, creds[u]) for r, u in
           (("admin", "admin"), ("billing_clerk", "clerk"), ("auditor", "auditor"))}
raw = app.test_client()
page = raw.get("/login")
ok = raw.post("/login", data={"username": "clerk", "password": creds["clerk"], "csrf_token": csrf_from(page)})
cookie = ok.headers.get("Set-Cookie", "")
check("session cookie is HttpOnly and SameSite=Lax", "HttpOnly" in cookie and "SameSite=Lax" in cookie, cookie)
home = clients["admin"].get("/dashboard")
check("security headers are set (CSP, nosniff, no-store)",
      "default-src 'self'" in home.headers.get("Content-Security-Policy", "")
      and home.headers.get("X-Content-Type-Options") == "nosniff"
      and home.headers.get("Cache-Control") == "no-store")

print("\n--- who may open what (app level) ---")
expected = {                               # path: {role: status}
    "/overview":  {"admin": 200, "billing_clerk": 200, "auditor": 200},
    "/customers": {"admin": 200, "billing_clerk": 200, "auditor": 403},
    "/cards":     {"admin": 200, "billing_clerk": 200, "auditor": 200},
    "/invoices":  {"admin": 403, "billing_clerk": 200, "auditor": 200},
    "/users":     {"admin": 200, "billing_clerk": 403, "auditor": 403},
    "/audit":     {"admin": 200, "billing_clerk": 403, "auditor": 200},
}
for path, per_role in expected.items():
    got = {r: clients[r].get(path).status_code for r in per_role}
    check(f"{path:11s} admin/clerk/auditor = {list(per_role.values())}", got == per_role, str(got))

for role, path, form in (
    ("auditor", "/customers/new", dict(name="X Y", email="x@y.zz", phone="12345", address="somewhere")),
    ("admin", "/customers/new", dict(name="X Y", email="x@y.zz", phone="12345", address="somewhere")),
    ("billing_clerk", "/users/new", dict(username="evil", full_name="Evil", password="Abcdefghij1", role="admin")),
    ("billing_clerk", "/customers/1/delete", {}),
    ("auditor", "/cards/1/reveal", {}),
):
    token = csrf_from(clients[role].get("/dashboard"))
    code = clients[role].post(path, data={**form, "csrf_token": token}).status_code
    check(f"{role} POST {path} is refused (403)", code == 403, str(code))

print("\n--- billing clerk workflow (encrypts on the way in) ---")
clerk = clients["billing_clerk"]
unique = f"Test Customer {int(time.time())}"
resp = post(clerk, "/customers/new", name=unique + " é中", email="t.customer@example.com",
            phone="+254 711 000 111", address="1 Test Lane, Nairobi")
check("customer saved and listed back decrypted (unicode survives)", unique in page_text(resp))
customers = vault.list_customers(db.connect_as("billing_clerk"))
mine = [c for c in customers if c["name"].startswith(unique)][0]
check("customer shows a CUST-xxxxx reference", mine["ref"].startswith("CUST-"))

resp = post(clerk, "/cards/new", customer_id=mine["customer_id"], pan="4242 4242 4242 4241",
            expiry="09/30", holder="TEST CUSTOMER")
check("card number failing the checksum is refused", "not valid" in page_text(resp))
resp = post(clerk, "/cards/new", customer_id=mine["customer_id"], pan="4242 4242 4242 4242",
            expiry="01/20", holder="TEST CUSTOMER")
check("expired card is refused", "expired" in page_text(resp))
resp = post(clerk, "/cards/new", customer_id=mine["customer_id"], pan="4242 4242 4242 4242",
            expiry="09/30", holder="TEST CUSTOMER")
check("valid card stored", "Card stored" in page_text(resp))
with root.cursor() as c:
    c.execute("SELECT MAX(card_id) AS id FROM cards WHERE customer_id = %s", (mine["customer_id"],))
    card_id = c.fetchone()["id"]
resp = post(clerk, f"/cards/{card_id}/reveal")
check("reveal decrypts the full card number", "4242 4242 4242 4242" in page_text(resp))
resp = post(clerk, "/invoices/new", card_id=card_id, amount="1500.50", description="Test invoice")
check("invoice created as Pending", "Pending" in page_text(resp))
with root.cursor() as c:
    c.execute("SELECT MAX(invoice_id) AS id FROM invoices WHERE card_id = %s", (card_id,))
    invoice_id = c.fetchone()["id"]
resp = post(clerk, f"/invoices/{invoice_id}/charge")
check("charging the stored card marks the invoice Paid", "ending 4242" in page_text(resp) and "Paid" in page_text(resp))
resp = post(clerk, f"/invoices/{invoice_id}/charge")
check("an invoice cannot be charged twice", "already Paid" in page_text(resp))
resp = post(clerk, "/invoices/new", card_id=card_id, amount="-5", description="bad")
check("negative amount is refused", "between" in page_text(resp))

print("\n--- the data really is encrypted in the database ---")
with root.cursor() as c:
    c.execute("SELECT pan_enc, expiry_enc, holder_enc FROM cards WHERE card_id = %s", (card_id,))
    row = c.fetchone()
    c.execute("SELECT name_enc, email_enc, phone_enc, address_enc FROM customers WHERE customer_id = %s",
              (mine["customer_id"],))
    crow = c.fetchone()
blob = b"".join(row.values()) + b"".join(crow.values())
check("no card number, name, email, phone or address in readable form",
      not any(s in blob for s in (b"4242", b"TEST CUSTOMER", b"Test Customer", b"example.com", b"711 000", b"Test Lane")))
if config.AES_MODE == "cbc":
    check("every encrypted value is IV (16 bytes) + whole AES blocks",
          all(len(v) >= 32 and (len(v) - 16) % 16 == 0 for v in list(row.values()) + list(crow.values())))
else:
    check("every encrypted value is whole AES blocks",
          all(len(v) >= 16 and len(v) % 16 == 0 for v in list(row.values()) + list(crow.values())))
post(clerk, "/cards/new", customer_id=mine["customer_id"], pan="4242 4242 4242 4242",
     expiry="09/30", holder="TEST CUSTOMER")
with root.cursor() as c:
    c.execute("SELECT pan_enc FROM cards WHERE customer_id = %s ORDER BY card_id", (mine["customer_id"],))
    pans = [r["pan_enc"] for r in c.fetchall()]
if config.AES_MODE == "cbc":
    check("same card number stored twice gives different ciphertext (random IV)", len(pans) == 2 and pans[0] != pans[1])
else:
    check("ECB mode: same card number gives identical ciphertext (known limitation, no IV)",
          len(pans) == 2 and pans[0] == pans[1])
with root.cursor() as c:
    if config.AES_MODE == "cbc":
        c.execute("SET SESSION block_encryption_mode = 'aes-256-cbc'")
        sql_good = ("SELECT CAST(AES_DECRYPT(SUBSTRING(pan_enc, 17), %s, SUBSTRING(pan_enc, 1, 16)) AS CHAR) AS pan "
                    "FROM cards WHERE card_id = %s")
        sql_bad = ("SELECT AES_DECRYPT(SUBSTRING(pan_enc, 17), %s, SUBSTRING(pan_enc, 1, 16)) AS pan "
                   "FROM cards WHERE card_id = %s")
    else:
        sql_good = "SELECT CAST(AES_DECRYPT(pan_enc, %s) AS CHAR) AS pan FROM cards WHERE card_id = %s"
        sql_bad = "SELECT AES_DECRYPT(pan_enc, %s) AS pan FROM cards WHERE card_id = %s"
    c.execute(sql_good, (vault.KEY_SENSITIVE, card_id))
    check("plain SQL AES_DECRYPT with the sensitive key recovers the card number", c.fetchone()["pan"] == "4242424242424242")
    c.execute(sql_bad, (vault.KEY_CONFIDENTIAL, card_id))
    check("the confidential key cannot decrypt card data", c.fetchone()["pan"] != b"4242424242424242")
    c.execute("SELECT SHA2(CONCAT(salt, %s), 256) AS h, password_hash FROM users WHERE username = 'admin'",
              (creds["admin"],))
    r = c.fetchone()
    check("password hash in the table equals SQL SHA2(CONCAT(salt, password), 256)", r["h"] == r["password_hash"])
    c.execute("SELECT COUNT(DISTINCT salt) AS salts, COUNT(*) AS users FROM users")
    r = c.fetchone()
    check("every user has their own salt", r["salts"] == r["users"])

print("\n--- MySQL itself refuses what a role may not do ---")


def denied(role, sql, params=None):
    conn = db.connect_as(role)
    try:
        with conn.cursor() as c:
            c.execute(sql, params or ())
            c.fetchall()
        return False
    except pymysql.err.OperationalError as err:
        return err.args[0] in (1142, 1143, 1044, 1370)
    finally:
        conn.close()


def allowed(role, sql, params=None):
    conn = db.connect_as(role)
    try:
        with conn.cursor() as c:
            c.execute(sql, params or ())
            c.fetchall()
        return True
    except pymysql.err.Error:
        return False
    finally:
        conn.close()


check("auditor cannot SELECT from the cards table", denied("auditor", "SELECT * FROM cards"))
check("auditor cannot SELECT from the customers table", denied("auditor", "SELECT * FROM customers"))
check("auditor cannot INSERT a customer", denied("auditor", "INSERT INTO customers (name_enc,email_enc,phone_enc,address_enc,created_by) VALUES ('a','b','c','d',1)"))
check("auditor cannot DELETE invoices", denied("auditor", "DELETE FROM invoices"))
check("auditor can read the audit view", allowed("auditor", "SELECT * FROM v_audit_trail LIMIT 1"))
check("auditor can read the invoice view", allowed("auditor", "SELECT * FROM v_invoice_details LIMIT 1"))
check("admin cannot read customer data columns", denied("admin", "SELECT name_enc FROM customers"))
check("admin cannot read the cards table", denied("admin", "SELECT * FROM cards"))
check("admin cannot touch invoices", denied("admin", "UPDATE invoices SET amount = 1"))
check("admin can list customer ids only", allowed("admin", "SELECT customer_id FROM customers"))
check("admin can manage users", allowed("admin", "SELECT user_id, username FROM users"))
check("clerk cannot DELETE customers", denied("billing_clerk", "DELETE FROM customers WHERE customer_id = 0"))
check("clerk cannot read the users table", denied("billing_clerk", "SELECT * FROM users"))
check("clerk cannot read the audit log table", denied("billing_clerk", "SELECT * FROM audit_log"))
check("clerk can read customers (encrypted columns)", allowed("billing_clerk", "SELECT customer_id FROM customers LIMIT 1"))
check("login account cannot read cards", denied("login", "SELECT * FROM cards"))

print("\n--- admin workflow ---")
admin = clients["admin"]
resp = post(admin, "/users/new", username="temp_auditor", full_name="Temp Auditor",
            password="TempPass12345", role="auditor")
check("admin creates a staff account", "Account created" in page_text(resp))
resp = post(admin, "/users/new", username="temp_weak", full_name="Weak", password="short", role="auditor")
check("weak password is refused", "at least 10" in page_text(resp))
resp = post(admin, "/users/new", username="temp_auditor", full_name="Dup", password="TempPass12345", role="auditor")
check("duplicate username is refused", "taken" in page_text(resp))
new_client("temp_auditor", "TempPass12345")
check("the new account can log in", True)
with root.cursor() as c:
    c.execute("SELECT user_id FROM users WHERE username = 'temp_auditor'")
    temp_id = c.fetchone()["user_id"]
post(admin, f"/users/{temp_id}/toggle", active="0")
page = app.test_client().get("/login")
tc = app.test_client()
refused = tc.post("/login", data={"username": "temp_auditor", "password": "TempPass12345",
                                  "csrf_token": csrf_from(tc.get("/login"))})
check("a deactivated account cannot log in", refused.status_code == 401)
resp = post(admin, f"/users/{temp_id}/delete")
check("admin deletes the account", "Account deleted" in page_text(resp))
resp = post(admin, "/users/%d/delete" % 1)
check("admin cannot delete their own account", "cannot delete your own" in page_text(resp))

resp = post(admin, f"/customers/{mine['customer_id']}/delete")
check("erasing a customer who has invoices is blocked", "invoices" in page_text(resp))
resp = post(clerk, "/customers/new", name="Erase Me", email="erase@example.com",
            phone="0700000000", address="Nowhere 1")
erase = [c for c in vault.list_customers(db.connect_as("billing_clerk")) if c["name"] == "Erase Me"][0]
post(clerk, "/cards/new", customer_id=erase["customer_id"], pan="5555 5555 5555 4444",
     expiry="12/30", holder="ERASE ME")
resp = post(admin, f"/customers/{erase['customer_id']}/delete")
check("admin erases a customer without invoices", "erased" in page_text(resp))
with root.cursor() as c:
    c.execute("SELECT COUNT(*) AS n FROM cards WHERE customer_id = %s", (erase["customer_id"],))
    check("their stored cards were erased with them", c.fetchone()["n"] == 0)

print("\n--- audit trail ---")
rows = vault.fetch_view(db.connect_as("auditor"), "v_audit_trail")
actions = {r["action"] for r in rows}
for wanted in ("LOGIN", "LOGIN_FAILED", "ADD_CUSTOMER", "ADD_CARD", "REVEAL_CARD", "CHARGE_INVOICE",
               "ADD_USER", "DELETE_USER", "DELETE_CUSTOMER", "ACCESS_DENIED"):
    check(f"audit trail recorded {wanted}", wanted in actions)
check("the audit trail never contains the card number", not any("4242" in str(r["detail"]) and "4242 4242" in str(r["detail"]) for r in rows))

print()
failures = results.count(False)
print(f"{len(results) - failures}/{len(results)} checks passed" + ("" if not failures else f"  ({failures} FAILED)"))
sys.exit(1 if failures else 0)
