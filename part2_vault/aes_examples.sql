-- ============================================================================
-- APT3090 Part 2: scripts that INSERT and RETRIEVE data with AES_ENCRYPT and
-- AES_DECRYPT (MySQL 8.0 / MariaDB 11.2+, AES-256-CBC).
-- Run after setup_db.py:  mysql -u root -p < aes_examples.sql
-- Older servers (XAMPP's MariaDB): use aes_examples_legacy_ecb.sql instead.
--
-- The demo passphrases below are NOT the ones in your .env, so these demo rows
-- cannot be read by the web app. The script deletes them again at the end.
-- ============================================================================
USE card_vault;
SET SESSION block_encryption_mode = 'aes-256-cbc';

-- A 256-bit AES key = SHA-256 of a passphrase (32 bytes). Two keys, because the
-- data has two protection levels: sensitive (card data) and confidential (customer data).
SET @key_sensitive    = UNHEX(SHA2('demo-sensitive-passphrase', 256));
SET @key_confidential = UNHEX(SHA2('demo-confidential-passphrase', 256));
SET @admin = (SELECT user_id FROM users WHERE username = 'admin');

-- ---------------------------------------------------------------------------
-- 1. INSERT confidential customer data. Every value gets its own random 16-byte
--    IV, stored in front of the ciphertext: CONCAT(iv, AES_ENCRYPT(value, key, iv)).
-- ---------------------------------------------------------------------------
SET @iv1 = RANDOM_BYTES(16), @iv2 = RANDOM_BYTES(16), @iv3 = RANDOM_BYTES(16), @iv4 = RANDOM_BYTES(16);
INSERT INTO customers (name_enc, email_enc, phone_enc, address_enc, created_by)
VALUES (CONCAT(@iv1, AES_ENCRYPT('Demo Person',            @key_confidential, @iv1)),
        CONCAT(@iv2, AES_ENCRYPT('demo.person@example.com', @key_confidential, @iv2)),
        CONCAT(@iv3, AES_ENCRYPT('+254 700 000 000',        @key_confidential, @iv3)),
        CONCAT(@iv4, AES_ENCRYPT('1 Demo Road, Nairobi',    @key_confidential, @iv4)),
        @admin);
SET @cust = LAST_INSERT_ID();

-- ---------------------------------------------------------------------------
-- 2. INSERT sensitive card data (key A). The brand is public, so it is plain text.
-- ---------------------------------------------------------------------------
SET @iv5 = RANDOM_BYTES(16), @iv6 = RANDOM_BYTES(16), @iv7 = RANDOM_BYTES(16);
INSERT INTO cards (customer_id, brand_id, pan_enc, expiry_enc, holder_enc, created_by)
VALUES (@cust,
        (SELECT brand_id FROM card_brands WHERE brand_name = 'Visa'),
        CONCAT(@iv5, AES_ENCRYPT('4111111111111111', @key_sensitive, @iv5)),
        CONCAT(@iv6, AES_ENCRYPT('12/30',            @key_sensitive, @iv6)),
        CONCAT(@iv7, AES_ENCRYPT('DEMO PERSON',      @key_sensitive, @iv7)),
        @admin);
SET @card = LAST_INSERT_ID();

-- ---------------------------------------------------------------------------
-- 3. INSERT public / plain information: the invoice row has no encrypted column.
-- ---------------------------------------------------------------------------
INSERT INTO invoices (card_id, status_id, amount, description, issued_by)
VALUES (@card, (SELECT status_id FROM invoice_statuses WHERE status_name = 'Pending'),
        99.00, 'SQL script demo', @admin);
SET @invoice = LAST_INSERT_ID();

-- ---------------------------------------------------------------------------
-- 4. RETRIEVE: decrypt with the right key (skip the 16 IV bytes, use them as the IV).
-- ---------------------------------------------------------------------------
SELECT customer_id,
       CAST(AES_DECRYPT(SUBSTRING(name_enc, 17),    @key_confidential, SUBSTRING(name_enc, 1, 16))    AS CHAR) AS name,
       CAST(AES_DECRYPT(SUBSTRING(email_enc, 17),   @key_confidential, SUBSTRING(email_enc, 1, 16))   AS CHAR) AS email,
       CAST(AES_DECRYPT(SUBSTRING(phone_enc, 17),   @key_confidential, SUBSTRING(phone_enc, 1, 16))   AS CHAR) AS phone,
       CAST(AES_DECRYPT(SUBSTRING(address_enc, 17), @key_confidential, SUBSTRING(address_enc, 1, 16)) AS CHAR) AS address
FROM customers WHERE customer_id = @cust;

SELECT c.card_id, b.brand_name,
       CAST(AES_DECRYPT(SUBSTRING(c.pan_enc, 17),    @key_sensitive, SUBSTRING(c.pan_enc, 1, 16))    AS CHAR) AS card_number,
       CAST(AES_DECRYPT(SUBSTRING(c.expiry_enc, 17), @key_sensitive, SUBSTRING(c.expiry_enc, 1, 16)) AS CHAR) AS expiry,
       CAST(AES_DECRYPT(SUBSTRING(c.holder_enc, 17), @key_sensitive, SUBSTRING(c.holder_enc, 1, 16)) AS CHAR) AS name_on_card
FROM cards c JOIN card_brands b ON b.brand_id = c.brand_id
WHERE c.card_id = @card;

-- ---------------------------------------------------------------------------
-- 5. What someone who steals the table (but not the keys) sees, and what the
--    wrong key gives (NULL, because the padding check fails).
-- ---------------------------------------------------------------------------
SELECT card_id, HEX(pan_enc) AS stored_card_number_as_hex FROM cards WHERE card_id = @card;

SELECT AES_DECRYPT(SUBSTRING(pan_enc, 17), @key_confidential, SUBSTRING(pan_enc, 1, 16)) AS wrong_key_result
FROM cards WHERE card_id = @card;

-- ---------------------------------------------------------------------------
-- 6. The views show public information without any key.
-- ---------------------------------------------------------------------------
SELECT * FROM v_public_overview WHERE invoice_id = @invoice;

-- ---------------------------------------------------------------------------
-- 7. Clean up the demo rows (deleting the customer removes their card too).
-- ---------------------------------------------------------------------------
DELETE FROM invoices  WHERE invoice_id  = @invoice;
DELETE FROM customers WHERE customer_id = @cust;
