"""
Builds the database from schema.sql and (optionally) fills it with demo data.

  python3 setup_db.py --seed          create everything + demo staff and demo data
  python3 setup_db.py --reset --seed  wipe the database and users first (DESTROYS DATA)

Needs .env (python3 make_env.py) and a MySQL account that may create databases and
users (DB_SETUP_USER / DB_SETUP_PASSWORD in .env).
"""

import argparse
import re
import secrets
import sys
from pathlib import Path

import config
import db

HERE = Path(__file__).parent


def split_statements(sql):
    """Split a SQL script on semicolons, ignoring -- comments and quoted text."""
    statements, buf, quote, i = [], [], None, 0
    while i < len(sql):
        ch = sql[i]
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
        elif sql.startswith("--", i):
            while i < len(sql) and sql[i] != "\n":
                i += 1
            continue
        elif ch == ";":
            text = "".join(buf).strip()
            if text:
                statements.append(text)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def run_schema(conn):
    quoted_db = f"`{config.DB_NAME}`"
    for stmt in split_statements((HERE / "schema.sql").read_text(encoding="utf-8")):
        head = re.sub(r"\s+", " ", stmt[:40]).upper()
        if not config.DB_ROLE_ACCOUNTS and head.startswith(("CREATE USER", "GRANT")):
            continue                               # single-account hosting: app-level roles only
        if not config.DB_ROLE_ACCOUNTS and head.startswith("CREATE DATABASE"):
            continue                               # the host already made the database
        with conn.cursor() as cur:
            cur.execute(stmt.replace("card_vault", quoted_db))
    conn.commit()


def check_aes(conn):
    """Prove this server can do the AES mode chosen in .env before anything is stored."""
    import vault
    with conn.cursor() as cur:
        try:
            cur.execute(f"SELECT {vault.ENC} AS b", vault.enc("selftest", vault.KEY_SENSITIVE))
            blob = cur.fetchone()["b"]
            cur.execute(f"SELECT {vault.dec('b')} AS v FROM (SELECT %s AS b) t",
                        (vault.KEY_SENSITIVE, blob))
            ok = cur.fetchone()["v"] == "selftest"
        except Exception as err:
            ok, detail = False, str(err)
        else:
            detail = "round trip returned the wrong text"
    if not ok:
        other = "ecb" if config.AES_MODE == "cbc" else "cbc"
        sys.exit(f"This MySQL server cannot do AES mode '{config.AES_MODE}' ({detail}).\n"
                 f"MySQL 8.0 and MariaDB 11.2+ support 'cbc'; older servers (such as the MariaDB in XAMPP) "
                 f"need AES_MODE=ecb in .env (the '{other}' setting).")
    print(f"AES self-test passed (mode: {config.AES_MODE}).")


def set_account_passwords(conn):
    if not config.DB_ROLE_ACCOUNTS:
        return
    with conn.cursor() as cur:
        for role in ("login", "admin", "billing_clerk", "auditor"):
            user, password = config.account_for(role)
            cur.execute(f"ALTER USER '{user}'@'localhost' IDENTIFIED BY %s", (password,))
    conn.commit()


def reset(conn):
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{config.DB_NAME}`")
        if config.DB_ROLE_ACCOUNTS:
            for user in ("vault_login", "vault_admin", "vault_clerk", "vault_auditor"):
                cur.execute(f"DROP USER IF EXISTS '{user}'@'localhost'")
    conn.commit()


def seed(conn):
    import vault                                   # imported late: needs the encryption keys
    demo_users = [
        ("admin", "Ada Admin", "admin"),
        ("clerk", "Carl Clerk", "billing_clerk"),
        ("auditor", "Audrey Auditor", "auditor"),
    ]
    credentials = []
    with conn.cursor() as cur:
        cur.execute(f"USE `{config.DB_NAME}`")
        for username, full_name, role in demo_users:
            cur.execute("SELECT 1 FROM users WHERE username = %s", (username,))
            if cur.fetchone():
                continue
            password = secrets.token_urlsafe(9) + "aA1"        # random, meets the policy
            salt, digest = vault.hash_password(password)
            cur.execute(
                "INSERT INTO users (username, password_hash, salt, full_name, role_id) "
                "SELECT %s, %s, %s, %s, role_id FROM roles WHERE role_name = %s",
                (username, digest, salt, full_name, role))
            credentials.append((username, password, role))
    conn.commit()

    # Demo customers, cards and invoices go through the same code the app uses,
    # as the billing clerk, so they are encrypted exactly like real data.
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM customers")
        has_data = cur.fetchone()["n"] > 0
        cur.execute("SELECT user_id FROM users WHERE username = 'clerk'")
        clerk_id = cur.fetchone()["user_id"]
    if not has_data:
        clerk = db.connect_as("billing_clerk")
        try:
            demo = [
                ("Wanjiru Kamau", "wanjiru@example.com", "+254 700 111 222",
                 "12 Kimathi Street, Nairobi", "4111 1111 1111 1111", "12/30", "WANJIRU KAMAU"),
                ("Brian Otieno", "brian@example.com", "+254 700 333 444",
                 "45 Nyerere Road, Kisumu", "5555 5555 5555 4444", "11/29", "BRIAN OTIENO"),
                ("Amina Hassan", "amina@example.com", "+254 700 555 666",
                 "8 Moi Avenue, Mombasa", "3782 822463 10005", "10/31", "AMINA HASSAN"),
            ]
            for name, email, phone, address, pan, expiry, holder in demo:
                cid = vault.add_customer(clerk, clerk_id, name, email, phone, address)
                card = vault.add_card(clerk, clerk_id, cid, pan, expiry, holder)
                inv = vault.create_invoice(clerk, clerk_id, card, "2500.00", "Monthly service plan")
                if name.startswith("Wanjiru"):
                    vault.charge_invoice(clerk, clerk_id, inv)
        finally:
            clerk.close()

    if credentials:
        text = "\n".join(f"{u:8s} {p}   ({r})" for u, p, r in credentials) + "\n"
        (HERE / "demo_credentials.txt").write_text(text, encoding="utf-8")
        print("\nDemo logins (also saved in demo_credentials.txt, keep it private):")
        print(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="drop the database and accounts first")
    parser.add_argument("--seed", action="store_true", help="add demo staff, customers, cards, invoices")
    args = parser.parse_args()

    setup_user = config.env("DB_SETUP_USER", "root")
    setup_pw = config.env("DB_SETUP_PASSWORD", "")
    try:
        conn = db.connect_setup(setup_user, setup_pw)
    except Exception as err:
        sys.exit(f"Could not connect to MySQL as {setup_user} at {config.DB_HOST}:{config.DB_PORT}: {err}")
    try:
        if args.reset:
            reset(conn)
            print("Old database and accounts removed.")
        check_aes(conn)
        run_schema(conn)
        print("Schema, views and role accounts created.")
        set_account_passwords(conn)
        if config.DB_ROLE_ACCOUNTS:
            print("Role account passwords set from .env.")
        if args.seed:
            seed(conn)
            print("Demo data ready.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
