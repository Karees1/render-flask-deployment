"""Database connections. A request connects as the MySQL account of the user's role."""

import pymysql
import pymysql.cursors

import config

# CBC mode: real AES-256 with an IV (MySQL's default is the weaker AES-128-ECB).
# ECB mode (old servers) needs no setting, and old MariaDB does not know this variable.
_INIT = "SET SESSION block_encryption_mode = 'aes-256-cbc'" if config.AES_MODE == "cbc" else None


def _connect(user, password, database=config.DB_NAME):
    options = dict(
        host=config.DB_HOST, port=config.DB_PORT,
        user=user, password=password, database=database,
        charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )
    if _INIT:
        options["init_command"] = _INIT
    if config.DB_SSL_CA:
        options["ssl"] = {"ca": config.DB_SSL_CA}
    return pymysql.connect(**options)


def connect_as(role):
    """role: 'login', 'admin', 'billing_clerk' or 'auditor'."""
    user, password = config.account_for(role)
    return _connect(user, password)


def connect_setup(user, password):
    """Powerful account used only by setup_db.py (no database selected yet)."""
    return _connect(user, password, database=None)
