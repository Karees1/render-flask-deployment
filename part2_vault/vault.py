"""
Business logic for the Credit Card Vault.

Every function takes an open database connection. The web app opens that
connection as the MySQL account of the logged-in user's role, so the database
itself enforces what each role may do.

Encryption: AES-256-CBC through MySQL's own AES_ENCRYPT / AES_DECRYPT. The key
is held by this program (from .env), never stored in the database. Each stored
value is  IV (16 random bytes) + ciphertext  in one VARBINARY column.
"""

import hashlib
import hmac
import os
import re
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation

import pymysql

import config


class VaultError(Exception):
    """A problem the user can fix (bad input, not allowed, record in use)."""


# ---------------------------------------------------------------------------
# Encryption helpers
# ---------------------------------------------------------------------------
def _key(passphrase):
    # Identical to SQL:  UNHEX(SHA2('passphrase', 256))  -> 32 bytes = AES-256 key
    return hashlib.sha256(passphrase.encode("utf-8")).digest()


KEY_SENSITIVE = _key(config.KEY_SENSITIVE)
KEY_CONFIDENTIAL = _key(config.KEY_CONFIDENTIAL)

if config.AES_MODE == "cbc":
    ENC = "CONCAT(%s, AES_ENCRYPT(%s, %s, %s))"        # needs params: iv, value, key, iv

    def enc(value, key):
        """Parameters for ENC: a fresh random IV for every value."""
        iv = os.urandom(16)
        return (iv, value, key, iv)

    def dec(column):
        """SQL fragment that decrypts a column (needs one parameter: the key)."""
        return (f"CAST(AES_DECRYPT(SUBSTRING({column}, 17), %s, SUBSTRING({column}, 1, 16))"
                f" AS CHAR CHARACTER SET utf8mb4)")
else:                                                   # legacy servers: AES-128-ECB, no IV
    ENC = "AES_ENCRYPT(%s, %s)"                         # needs params: value, key

    def enc(value, key):
        return (value, key)

    def dec(column):
        return f"CAST(AES_DECRYPT({column}, %s) AS CHAR CHARACTER SET utf8mb4)"


def _plain(value):
    return value if value is not None else "[cannot decrypt]"


# ---------------------------------------------------------------------------
# Passwords (SHA-2, salted)
# ---------------------------------------------------------------------------
def hash_password(password, salt=None):
    """Return (salt_hex, hash_hex). Same result as SQL: SHA2(CONCAT(salt, password), 256)."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return salt, digest


def check_password_policy(password):
    if len(password) < 10:
        raise VaultError("Password must be at least 10 characters.")
    if not (re.search(r"[a-z]", password) and re.search(r"[A-Z]", password)
            and re.search(r"\d", password)):
        raise VaultError("Password needs a lowercase letter, an uppercase letter and a digit.")


def find_user(conn, username):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT u.user_id, u.username, u.password_hash, u.salt, u.full_name, "
            "u.is_active, r.role_name "
            "FROM users u JOIN roles r ON r.role_id = u.role_id WHERE u.username = %s",
            (username,))
        return cur.fetchone()


def verify_login(conn, username, password):
    """Return the user row if the credentials are right and the account is active."""
    user = find_user(conn, username)
    if user is None:
        hash_password(password, "0" * 32)                 # same work as a real check
        return None
    _, digest = hash_password(password, user["salt"])
    if not hmac.compare_digest(digest, user["password_hash"]) or not user["is_active"]:
        return None
    return user


def audit(conn, user_id, action, table=None, target_id=None, detail=None):
    """Write one audit line (the caller commits)."""
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO audit_log (user_id, action, target_table, target_id, detail) "
            "VALUES (%s, %s, %s, %s, %s)",
            (user_id, action, table, target_id, (detail or "")[:200] or None))


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def _text(value, label, minimum, maximum):
    value = (value or "").strip()
    if not minimum <= len(value) <= maximum:
        raise VaultError(f"{label} must be {minimum}-{maximum} characters.")
    return value


def luhn_ok(number):
    """Luhn checksum: catches typing mistakes in card numbers."""
    total, flip = 0, False
    for ch in reversed(number):
        digit = int(ch)
        if flip:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
        flip = not flip
    return total % 10 == 0


def detect_brand(pan):
    if pan.startswith("4"):
        return "Visa"
    if re.match(r"^(5[1-5]|222[1-9]|22[3-9]\d|2[3-6]\d\d|27[01]\d|2720)", pan):
        return "Mastercard"
    if pan[:2] in ("34", "37"):
        return "American Express"
    return "Other"


def _parse_expiry(text):
    match = re.fullmatch(r"(0[1-9]|1[0-2])\s*/\s*(\d{2})", (text or "").strip())
    if not match:
        raise VaultError("Expiry must look like MM/YY, for example 09/28.")
    month, year = int(match.group(1)), 2000 + int(match.group(2))
    return month, year


def _expired(month, year):
    today = date.today()
    return (year, month) < (today.year, today.month)     # valid through the end of the month


def mask(pan):
    return "**** **** **** " + pan[-4:]


def group_pan(pan):
    return " ".join(pan[i:i + 4] for i in range(0, len(pan), 4))


# ---------------------------------------------------------------------------
# Customers (confidential, encrypted)
# ---------------------------------------------------------------------------
def customer_ref(customer_id):
    return f"CUST-{customer_id:05d}"


def _clean_customer(name, email, phone, address):
    name = _text(name, "Name", 2, 100)
    email = _text(email, "Email", 5, 120)
    phone = _text(phone, "Phone", 5, 30)
    address = _text(address, "Address", 5, 200)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise VaultError("That email address does not look right.")
    return name, email, phone, address


def add_customer(conn, user_id, name, email, phone, address):
    name, email, phone, address = _clean_customer(name, email, phone, address)
    k = KEY_CONFIDENTIAL
    with conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO customers (name_enc, email_enc, phone_enc, address_enc, created_by) "
            f"VALUES ({ENC}, {ENC}, {ENC}, {ENC}, %s)",
            (*enc(name, k), *enc(email, k), *enc(phone, k), *enc(address, k), user_id))
        new_id = cur.lastrowid
    audit(conn, user_id, "ADD_CUSTOMER", "customers", new_id)
    conn.commit()
    return new_id


def list_customers(conn):
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT customer_id, {dec('name_enc')} AS name, {dec('email_enc')} AS email, "
            f"{dec('phone_enc')} AS phone, {dec('address_enc')} AS address "
            f"FROM customers ORDER BY customer_id",
            (KEY_CONFIDENTIAL,) * 4)
        rows = cur.fetchall()
    for row in rows:
        row["ref"] = customer_ref(row["customer_id"])
        for field in ("name", "email", "phone", "address"):
            row[field] = _plain(row[field])
    return rows


def get_customer(conn, customer_id):
    for row in list_customers(conn):
        if row["customer_id"] == customer_id:
            return row
    raise VaultError("Customer not found.")


def update_customer(conn, user_id, customer_id, name, email, phone, address):
    name, email, phone, address = _clean_customer(name, email, phone, address)
    k = KEY_CONFIDENTIAL
    with conn.cursor() as cur:
        cur.execute(
            f"UPDATE customers SET name_enc = {ENC}, email_enc = {ENC}, "
            f"phone_enc = {ENC}, address_enc = {ENC} WHERE customer_id = %s",
            (*enc(name, k), *enc(email, k), *enc(phone, k), *enc(address, k), customer_id))
        if cur.rowcount == 0:
            raise VaultError("Customer not found.")
    audit(conn, user_id, "UPDATE_CUSTOMER", "customers", customer_id)
    conn.commit()


def delete_customer(conn, user_id, customer_id):
    """Admin: erase a customer and their stored cards (blocked if invoices exist)."""
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM customers WHERE customer_id = %s", (customer_id,))
            if cur.rowcount == 0:
                raise VaultError("Customer not found.")
        audit(conn, user_id, "DELETE_CUSTOMER", "customers", customer_id)
        conn.commit()
    except pymysql.err.IntegrityError:
        conn.rollback()
        raise VaultError("This customer has invoices, which must be kept. Erase is blocked.")


def list_customer_refs(conn):
    """Admin: references only. The admin account cannot read customer data."""
    with conn.cursor() as cur:
        cur.execute("SELECT customer_id FROM customers ORDER BY customer_id")
        return [{"customer_id": r["customer_id"], "ref": customer_ref(r["customer_id"])}
                for r in cur.fetchall()]


# ---------------------------------------------------------------------------
# Stored cards (sensitive, encrypted)
# ---------------------------------------------------------------------------
def add_card(conn, user_id, customer_id, pan, expiry, holder):
    pan = re.sub(r"[ -]", "", pan or "")
    if not (pan.isdigit() and 13 <= len(pan) <= 19) or not luhn_ok(pan):
        raise VaultError("That card number is not valid (failed the checksum).")
    month, year = _parse_expiry(expiry)
    if _expired(month, year):
        raise VaultError("That card has expired.")
    holder = _text(holder, "Name on card", 2, 60)
    expiry_text = f"{month:02d}/{year % 100:02d}"
    brand = detect_brand(pan)
    k = KEY_SENSITIVE
    with conn.cursor() as cur:
        cur.execute("SELECT brand_id FROM card_brands WHERE brand_name = %s", (brand,))
        brand_id = cur.fetchone()["brand_id"]
        try:
            cur.execute(
                f"INSERT INTO cards (customer_id, brand_id, pan_enc, expiry_enc, holder_enc, created_by) "
                f"VALUES (%s, %s, {ENC}, {ENC}, {ENC}, %s)",
                (customer_id, brand_id, *enc(pan, k), *enc(expiry_text, k),
                 *enc(holder, k), user_id))
        except pymysql.err.IntegrityError:
            conn.rollback()
            raise VaultError("Pick an existing customer.")
        new_id = cur.lastrowid
    audit(conn, user_id, "ADD_CARD", "cards", new_id, f"{brand} {mask(pan)}")
    conn.commit()
    return new_id


def reveal_card(conn, user_id, card_id):
    """Decrypt a stored card. Every reveal is written to the audit trail."""
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT card_id, {dec('pan_enc')} AS pan, {dec('expiry_enc')} AS expiry, "
            f"{dec('holder_enc')} AS holder FROM cards WHERE card_id = %s",
            (KEY_SENSITIVE,) * 3 + (card_id,))
        row = cur.fetchone()
    if row is None:
        raise VaultError("Card not found.")
    audit(conn, user_id, "REVEAL_CARD", "cards", card_id)
    conn.commit()
    return {"card_id": card_id, "pan": group_pan(_plain(row["pan"])),
            "expiry": _plain(row["expiry"]), "holder": _plain(row["holder"])}


def delete_card(conn, user_id, card_id):
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM cards WHERE card_id = %s", (card_id,))
            if cur.rowcount == 0:
                raise VaultError("Card not found.")
        audit(conn, user_id, "DELETE_CARD", "cards", card_id)
        conn.commit()
    except pymysql.err.IntegrityError:
        conn.rollback()
        raise VaultError("This card has invoices, which must be kept. Delete is blocked.")


# ---------------------------------------------------------------------------
# Invoices
# ---------------------------------------------------------------------------
def _status_id(cur, name):
    cur.execute("SELECT status_id FROM invoice_statuses WHERE status_name = %s", (name,))
    return cur.fetchone()["status_id"]


def create_invoice(conn, user_id, card_id, amount_text, description):
    try:
        amount = Decimal((amount_text or "").strip()).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise VaultError("Amount must be a number, for example 1500.00.")
    if not Decimal("0.01") <= amount <= Decimal("1000000"):
        raise VaultError("Amount must be between 0.01 and 1,000,000.")
    description = _text(description, "Description", 3, 200)
    with conn.cursor() as cur:
        status = _status_id(cur, "Pending")
        try:
            cur.execute(
                "INSERT INTO invoices (card_id, status_id, amount, description, issued_by) "
                "VALUES (%s, %s, %s, %s, %s)", (card_id, status, amount, description, user_id))
        except pymysql.err.IntegrityError:
            conn.rollback()
            raise VaultError("Pick a stored card.")
        new_id = cur.lastrowid
    audit(conn, user_id, "CREATE_INVOICE", "invoices", new_id, f"amount {amount}")
    conn.commit()
    return new_id


def charge_invoice(conn, user_id, invoice_id):
    """Reuse the stored card for a pending invoice (a simulation: no real payment)."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT i.invoice_id, i.card_id, s.status_name FROM invoices i "
            "JOIN invoice_statuses s ON s.status_id = i.status_id WHERE i.invoice_id = %s",
            (invoice_id,))
        inv = cur.fetchone()
        if inv is None:
            raise VaultError("Invoice not found.")
        if inv["status_name"] != "Pending":
            raise VaultError(f"Invoice is already {inv['status_name']}.")
        cur.execute(
            f"SELECT {dec('pan_enc')} AS pan, {dec('expiry_enc')} AS expiry "
            f"FROM cards WHERE card_id = %s", (KEY_SENSITIVE,) * 2 + (inv["card_id"],))
        card = cur.fetchone()
        pan, expiry = card["pan"], card["expiry"]
        ok = bool(pan and expiry and luhn_ok(pan) and not _expired(*_parse_expiry(expiry)))
        new_status = _status_id(cur, "Paid" if ok else "Failed")
        cur.execute("UPDATE invoices SET status_id = %s WHERE invoice_id = %s",
                    (new_status, invoice_id))
    last4 = pan[-4:] if pan else "????"
    audit(conn, user_id, "CHARGE_INVOICE", "invoices", invoice_id,
          f"{'paid' if ok else 'failed'} with card ending {last4}")
    conn.commit()
    return ok, last4


# ---------------------------------------------------------------------------
# Staff accounts (admin)
# ---------------------------------------------------------------------------
def list_users(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT u.user_id, u.username, u.full_name, r.role_name, u.is_active, u.created_at "
            "FROM users u JOIN roles r ON r.role_id = u.role_id ORDER BY u.user_id")
        return cur.fetchall()


def add_user(conn, admin_id, username, full_name, password, role_name):
    username = _text(username, "Username", 3, 50)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", username):
        raise VaultError("Username may only use letters, digits, _ . and -")
    full_name = _text(full_name, "Full name", 2, 100)
    check_password_policy(password)
    salt, digest = hash_password(password)
    with conn.cursor() as cur:
        cur.execute("SELECT role_id FROM roles WHERE role_name = %s", (role_name,))
        role = cur.fetchone()
        if role is None:
            raise VaultError("Unknown role.")
        try:
            cur.execute(
                "INSERT INTO users (username, password_hash, salt, full_name, role_id) "
                "VALUES (%s, %s, %s, %s, %s)",
                (username, digest, salt, full_name, role["role_id"]))
        except pymysql.err.IntegrityError:
            conn.rollback()
            raise VaultError("That username is taken.")
        new_id = cur.lastrowid
    audit(conn, admin_id, "ADD_USER", "users", new_id, f"{username} as {role_name}")
    conn.commit()
    return new_id


def set_user_active(conn, admin_id, user_id, active):
    if user_id == admin_id and not active:
        raise VaultError("You cannot deactivate your own account.")
    with conn.cursor() as cur:
        cur.execute("UPDATE users SET is_active = %s WHERE user_id = %s", (bool(active), user_id))
        if cur.rowcount == 0:
            raise VaultError("User not found.")
    audit(conn, admin_id, "ACTIVATE_USER" if active else "DEACTIVATE_USER", "users", user_id)
    conn.commit()


def delete_user(conn, admin_id, user_id):
    if user_id == admin_id:
        raise VaultError("You cannot delete your own account.")
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
            if cur.rowcount == 0:
                raise VaultError("User not found.")
        audit(conn, admin_id, "DELETE_USER", "users", user_id)
        conn.commit()
    except pymysql.err.IntegrityError:
        conn.rollback()
        raise VaultError("That user has records. Deactivate the account instead of deleting it.")


# ---------------------------------------------------------------------------
# Views (read-only tables shown in the app)
# ---------------------------------------------------------------------------
VIEW_TITLES = {
    "v_public_overview": "Public overview (no amounts, no personal data)",
    "v_invoice_details": "Invoice details (confidential)",
    "v_card_summary": "Stored cards (no card data)",
    "v_audit_trail": "Audit trail",
}


def fetch_view(conn, view_name):
    if view_name not in VIEW_TITLES:                      # never build SQL from user input
        raise VaultError("Unknown view.")
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM {view_name} ORDER BY 1 DESC LIMIT 200")
        return cur.fetchall()
