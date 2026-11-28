-- ============================================================================
-- APT3090 Part 2 - Credit Card Vault: schema, views, and database accounts
-- Target: MySQL 8.0 (AES-256-CBC with an IV needs MySQL 8 / MariaDB 11.2+)
-- Safe to run more than once. To start from nothing: DROP DATABASE card_vault;
-- ============================================================================

CREATE DATABASE IF NOT EXISTS card_vault
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE card_vault;

-- ---------------------------------------------------------------------------
-- DATA CLASSIFICATION (drives how each column is protected)
--   SENSITIVE    card number, expiry, name on card  -> AES-256 encrypted, key A
--   CONFIDENTIAL customer name, email, phone, address -> AES-256 encrypted, key B
--                invoice amounts, audit trail      -> access control + views
--                                                     (kept readable because the
--                                                      database must add them up)
--   CREDENTIALS  passwords                          -> salted SHA-256 hash only
--   PUBLIC       roles, card brands, invoice statuses, customer reference code
--                (CUST-00001), invoice dates         -> plain text
--   NOT STORED   CVV/CVC (PCI DSS forbids keeping it after authorization)
-- ---------------------------------------------------------------------------

-- ---------- lookup tables (public) ----------
CREATE TABLE IF NOT EXISTS roles (
  role_id    TINYINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  role_name  VARCHAR(30)      NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS card_brands (
  brand_id   TINYINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  brand_name VARCHAR(30)      NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS invoice_statuses (
  status_id   TINYINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  status_name VARCHAR(30)      NOT NULL UNIQUE
) ENGINE=InnoDB;

-- ---------- staff accounts (credentials) ----------
CREATE TABLE IF NOT EXISTS users (
  user_id       INT UNSIGNED     NOT NULL AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(50)      NOT NULL UNIQUE,
  password_hash CHAR(64)         NOT NULL,   -- SHA2(CONCAT(salt, password), 256)
  salt          CHAR(32)         NOT NULL,   -- 16 random bytes as hex, one per user
  full_name     VARCHAR(100)     NOT NULL,
  role_id       TINYINT UNSIGNED NOT NULL,
  is_active     BOOLEAN          NOT NULL DEFAULT TRUE,
  created_at    TIMESTAMP        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles (role_id)
) ENGINE=InnoDB;

-- ---------- customers (confidential, encrypted) ----------
-- Each *_enc column holds: 16-byte random IV followed by the AES ciphertext,
-- so every value has its own IV and no separate IV column is needed.
CREATE TABLE IF NOT EXISTS customers (
  customer_id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  name_enc    VARBINARY(2048) NOT NULL,
  email_enc   VARBINARY(2048) NOT NULL,
  phone_enc   VARBINARY(2048) NOT NULL,
  address_enc VARBINARY(2048) NOT NULL,
  created_by  INT UNSIGNED    NOT NULL,
  created_at  TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_customers_user FOREIGN KEY (created_by) REFERENCES users (user_id)
) ENGINE=InnoDB;

-- ---------- stored cards (sensitive, encrypted) ----------
CREATE TABLE IF NOT EXISTS cards (
  card_id     INT UNSIGNED     NOT NULL AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED     NOT NULL,
  brand_id    TINYINT UNSIGNED NOT NULL,
  pan_enc     VARBINARY(1024)  NOT NULL,     -- card number
  expiry_enc  VARBINARY(1024)  NOT NULL,     -- MM/YY
  holder_enc  VARBINARY(1024)  NOT NULL,     -- name on card
  created_by  INT UNSIGNED     NOT NULL,
  created_at  TIMESTAMP        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_cards_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_cards_brand FOREIGN KEY (brand_id) REFERENCES card_brands (brand_id),
  CONSTRAINT fk_cards_user  FOREIGN KEY (created_by) REFERENCES users (user_id)
) ENGINE=InnoDB;

-- ---------- invoices ----------
-- No customer_id here: the customer is reached through card_id -> cards.customer_id.
-- Storing both would be a transitive dependency and break 3NF.
CREATE TABLE IF NOT EXISTS invoices (
  invoice_id  INT UNSIGNED     NOT NULL AUTO_INCREMENT PRIMARY KEY,
  card_id     INT UNSIGNED     NOT NULL,
  status_id   TINYINT UNSIGNED NOT NULL,
  amount      DECIMAL(12,2)    NOT NULL,
  description VARCHAR(200)     NOT NULL,
  issued_by   INT UNSIGNED     NOT NULL,
  issued_at   TIMESTAMP        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_invoice_amount CHECK (amount > 0),
  CONSTRAINT fk_invoices_card   FOREIGN KEY (card_id)   REFERENCES cards (card_id),
  CONSTRAINT fk_invoices_status FOREIGN KEY (status_id) REFERENCES invoice_statuses (status_id),
  CONSTRAINT fk_invoices_user   FOREIGN KEY (issued_by) REFERENCES users (user_id)
) ENGINE=InnoDB;

-- ---------- audit trail ----------
CREATE TABLE IF NOT EXISTS audit_log (
  log_id       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id      INT UNSIGNED    NULL,         -- NULL: failed login for unknown name
  action       VARCHAR(60)     NOT NULL,
  target_table VARCHAR(40)     NULL,
  target_id    INT UNSIGNED    NULL,
  detail       VARCHAR(200)    NULL,
  logged_at    TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE SET NULL
) ENGINE=InnoDB;

-- ---------- reference data ----------
INSERT IGNORE INTO roles (role_name) VALUES ('admin'), ('billing_clerk'), ('auditor');
INSERT IGNORE INTO card_brands (brand_name) VALUES ('Visa'), ('Mastercard'), ('American Express'), ('Other');
INSERT IGNORE INTO invoice_statuses (status_name) VALUES ('Pending'), ('Paid'), ('Failed'), ('Void');

-- ============================================================================
-- VIEWS (4). None of them contains an encryption key or decrypts anything:
-- keys never live in the database. They run with the definer's rights, so a
-- role can be given a view without being given the tables under it.
-- ============================================================================

-- 1. Public information only: no amounts, no personal data
CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_public_overview AS
SELECT i.invoice_id,
       CONCAT('CUST-', LPAD(c.customer_id, 5, '0')) AS customer_ref,
       b.brand_name,
       s.status_name,
       DATE(i.issued_at) AS issued_date
FROM invoices i
JOIN cards cd             ON cd.card_id = i.card_id
JOIN customers c          ON c.customer_id = cd.customer_id
JOIN card_brands b        ON b.brand_id = cd.brand_id
JOIN invoice_statuses s   ON s.status_id = i.status_id;

-- 2. Confidential: invoice amounts and who issued them
CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_invoice_details AS
SELECT i.invoice_id,
       CONCAT('CUST-', LPAD(c.customer_id, 5, '0')) AS customer_ref,
       i.card_id,
       b.brand_name,
       i.amount,
       s.status_name,
       i.description,
       u.username AS issued_by,
       i.issued_at
FROM invoices i
JOIN cards cd             ON cd.card_id = i.card_id
JOIN customers c          ON c.customer_id = cd.customer_id
JOIN card_brands b        ON b.brand_id = cd.brand_id
JOIN invoice_statuses s   ON s.status_id = i.status_id
JOIN users u              ON u.user_id = i.issued_by;

-- 3. Stored cards without any card data (the encrypted columns are left out)
CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_card_summary AS
SELECT cd.card_id,
       CONCAT('CUST-', LPAD(cd.customer_id, 5, '0')) AS customer_ref,
       b.brand_name,
       u.username AS stored_by,
       cd.created_at
FROM cards cd
JOIN card_brands b ON b.brand_id = cd.brand_id
JOIN users u       ON u.user_id = cd.created_by;

-- 4. Who did what, readable (no password data)
CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_audit_trail AS
SELECT a.log_id,
       COALESCE(u.username, '(unknown)') AS username,
       r.role_name,
       a.action,
       a.target_table,
       a.target_id,
       a.detail,
       a.logged_at
FROM audit_log a
LEFT JOIN users u ON u.user_id = a.user_id
LEFT JOIN roles r ON r.role_id = u.role_id;

-- ============================================================================
-- DATABASE ACCOUNTS: one per role, so the database itself refuses what a role
-- may not do (the web app also checks, but this is the second lock).
-- The passwords below are placeholders: setup_db.py replaces them with the
-- values in your .env file.
-- ============================================================================
CREATE USER IF NOT EXISTS 'vault_login'@'localhost'   IDENTIFIED BY 'placeholder-login';
CREATE USER IF NOT EXISTS 'vault_admin'@'localhost'   IDENTIFIED BY 'placeholder-admin';
CREATE USER IF NOT EXISTS 'vault_clerk'@'localhost'   IDENTIFIED BY 'placeholder-clerk';
CREATE USER IF NOT EXISTS 'vault_auditor'@'localhost' IDENTIFIED BY 'placeholder-auditor';

-- Login account: can only look a user up and write an audit line
GRANT SELECT ON card_vault.users     TO 'vault_login'@'localhost';
GRANT SELECT ON card_vault.roles     TO 'vault_login'@'localhost';
GRANT INSERT ON card_vault.audit_log TO 'vault_login'@'localhost';

-- admin: manages staff accounts; can erase customers/cards but cannot read them
GRANT SELECT, INSERT, UPDATE, DELETE ON card_vault.users TO 'vault_admin'@'localhost';
GRANT SELECT ON card_vault.roles                         TO 'vault_admin'@'localhost';
GRANT SELECT (customer_id) ON card_vault.customers       TO 'vault_admin'@'localhost';
GRANT DELETE ON card_vault.customers                     TO 'vault_admin'@'localhost';
GRANT SELECT (card_id) ON card_vault.cards               TO 'vault_admin'@'localhost';
GRANT DELETE ON card_vault.cards                         TO 'vault_admin'@'localhost';
GRANT INSERT ON card_vault.audit_log                     TO 'vault_admin'@'localhost';
GRANT SELECT ON card_vault.v_public_overview             TO 'vault_admin'@'localhost';
GRANT SELECT ON card_vault.v_card_summary                TO 'vault_admin'@'localhost';
GRANT SELECT ON card_vault.v_audit_trail                 TO 'vault_admin'@'localhost';

-- billing clerk: day-to-day work (customers, stored cards, invoices); cannot delete
GRANT SELECT, INSERT, UPDATE ON card_vault.customers  TO 'vault_clerk'@'localhost';
GRANT SELECT, INSERT, UPDATE ON card_vault.cards      TO 'vault_clerk'@'localhost';
GRANT SELECT, INSERT, UPDATE ON card_vault.invoices   TO 'vault_clerk'@'localhost';
GRANT SELECT ON card_vault.card_brands                TO 'vault_clerk'@'localhost';
GRANT SELECT ON card_vault.invoice_statuses           TO 'vault_clerk'@'localhost';
GRANT INSERT ON card_vault.audit_log                  TO 'vault_clerk'@'localhost';
GRANT SELECT ON card_vault.v_public_overview          TO 'vault_clerk'@'localhost';
GRANT SELECT ON card_vault.v_invoice_details          TO 'vault_clerk'@'localhost';
GRANT SELECT ON card_vault.v_card_summary             TO 'vault_clerk'@'localhost';

-- auditor: read-only, through views only (no table access at all)
GRANT SELECT ON card_vault.v_public_overview TO 'vault_auditor'@'localhost';
GRANT SELECT ON card_vault.v_invoice_details TO 'vault_auditor'@'localhost';
GRANT SELECT ON card_vault.v_card_summary    TO 'vault_auditor'@'localhost';
GRANT SELECT ON card_vault.v_audit_trail     TO 'vault_auditor'@'localhost';
GRANT INSERT ON card_vault.audit_log         TO 'vault_auditor'@'localhost';
