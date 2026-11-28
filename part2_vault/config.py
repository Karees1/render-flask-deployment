"""
Settings, read from environment variables or from a .env file next to this file.
Create .env with:  python3 make_env.py   (it generates fresh random keys and passwords)
Nothing secret is written in the source code.
"""

import os
from pathlib import Path


def _load_env_file():
    path = Path(__file__).with_name(".env")
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


_load_env_file()


def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError(
            f"Missing setting {name}. Run 'python3 make_env.py' to create a .env file.")
    return value


# --- database ---
DB_HOST = env("DB_HOST", "127.0.0.1")
DB_PORT = int(env("DB_PORT", "3306"))
DB_NAME = env("DB_NAME", "card_vault")
DB_SSL_CA = env("DB_SSL_CA")                       # path to a CA file if the DB needs TLS

# 1 = one MySQL account per role (needs permission to CREATE USER / GRANT)
# 0 = a single account for everything (some free hosts only allow this); the
#     app still enforces roles, but the database no longer does
DB_ROLE_ACCOUNTS = env("DB_ROLE_ACCOUNTS", "1") == "1"

_ROLE_USERS = {
    "login": "vault_login",
    "admin": "vault_admin",
    "billing_clerk": "vault_clerk",
    "auditor": "vault_auditor",
}
_ROLE_PW_SETTING = {
    "login": "DB_PW_LOGIN",
    "admin": "DB_PW_ADMIN",
    "billing_clerk": "DB_PW_CLERK",
    "auditor": "DB_PW_AUDITOR",
}


def account_for(role):
    """(mysql user, password) to use for a role ('login' is the pre-login account)."""
    if DB_ROLE_ACCOUNTS:
        return _ROLE_USERS[role], env(_ROLE_PW_SETTING[role], required=True)
    return env("DB_SINGLE_USER", required=True), env("DB_SINGLE_PASSWORD", required=True)


# "cbc" = AES-256-CBC with a random IV per value (MySQL 8.0+, MariaDB 11.2+)
# "ecb" = MySQL/MariaDB's built-in AES-128-ECB for older servers such as the MariaDB in XAMPP.
#         It works, but identical values encrypt identically. Say so in the report.
AES_MODE = env("AES_MODE", "cbc").lower()
if AES_MODE not in ("cbc", "ecb"):
    raise RuntimeError("AES_MODE must be cbc or ecb")

# --- encryption keys (passphrases; a 256-bit AES key is derived with SHA-256) ---
KEY_SENSITIVE = env("VAULT_KEY_SENSITIVE", required=True)         # card data
KEY_CONFIDENTIAL = env("VAULT_KEY_CONFIDENTIAL", required=True)   # customer personal data

# --- web app ---
SECRET_KEY = env("FLASK_SECRET_KEY", required=True)
FORCE_HTTPS = env("FORCE_HTTPS", "0") == "1"      # 1 on the hosted site: Secure cookies + HSTS
