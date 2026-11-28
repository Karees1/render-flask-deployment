-- ============================================================================
-- Same idea as aes_examples.sql, for OLD servers that only have the two-argument
-- AES_ENCRYPT(value, key): MariaDB before 11.2 (such as the one in XAMPP).
-- This is AES-128-ECB with no IV: the same value always encrypts to the same bytes,
-- which leaks patterns. Mention this limitation in the report.
-- Use with AES_MODE=ecb in .env.   Run: mysql -u root -p < aes_examples_legacy_ecb.sql
-- ============================================================================
USE card_vault;

SET @key_sensitive    = UNHEX(SHA2('demo-sensitive-passphrase', 256));
SET @key_confidential = UNHEX(SHA2('demo-confidential-passphrase', 256));
SET @admin = (SELECT user_id FROM users WHERE username = 'admin');

-- INSERT: confidential customer data, then sensitive card data, then plain invoice data
INSERT INTO customers (name_enc, email_enc, phone_enc, address_enc, created_by)
VALUES (AES_ENCRYPT('Demo Person',             @key_confidential),
        AES_ENCRYPT('demo.person@example.com', @key_confidential),
        AES_ENCRYPT('+254 700 000 000',        @key_confidential),
        AES_ENCRYPT('1 Demo Road, Nairobi',    @key_confidential),
        @admin);
SET @cust = LAST_INSERT_ID();

INSERT INTO cards (customer_id, brand_id, pan_enc, expiry_enc, holder_enc, created_by)
VALUES (@cust, (SELECT brand_id FROM card_brands WHERE brand_name = 'Visa'),
        AES_ENCRYPT('4111111111111111', @key_sensitive),
        AES_ENCRYPT('12/30',            @key_sensitive),
        AES_ENCRYPT('DEMO PERSON',      @key_sensitive),
        @admin);
SET @card = LAST_INSERT_ID();

INSERT INTO invoices (card_id, status_id, amount, description, issued_by)
VALUES (@card, (SELECT status_id FROM invoice_statuses WHERE status_name = 'Pending'),
        99.00, 'SQL script demo', @admin);
SET @invoice = LAST_INSERT_ID();

-- RETRIEVE
SELECT customer_id,
       CAST(AES_DECRYPT(name_enc,    @key_confidential) AS CHAR) AS name,
       CAST(AES_DECRYPT(email_enc,   @key_confidential) AS CHAR) AS email,
       CAST(AES_DECRYPT(phone_enc,   @key_confidential) AS CHAR) AS phone,
       CAST(AES_DECRYPT(address_enc, @key_confidential) AS CHAR) AS address
FROM customers WHERE customer_id = @cust;

SELECT c.card_id, b.brand_name,
       CAST(AES_DECRYPT(c.pan_enc,    @key_sensitive) AS CHAR) AS card_number,
       CAST(AES_DECRYPT(c.expiry_enc, @key_sensitive) AS CHAR) AS expiry,
       CAST(AES_DECRYPT(c.holder_enc, @key_sensitive) AS CHAR) AS name_on_card
FROM cards c JOIN card_brands b ON b.brand_id = c.brand_id WHERE c.card_id = @card;

-- What a thief of the table sees, and the wrong key
SELECT card_id, HEX(pan_enc) AS stored_card_number_as_hex FROM cards WHERE card_id = @card;
SELECT AES_DECRYPT(pan_enc, @key_confidential) AS wrong_key_result FROM cards WHERE card_id = @card;

SELECT * FROM v_public_overview WHERE invoice_id = @invoice;

-- Clean up
DELETE FROM invoices  WHERE invoice_id  = @invoice;
DELETE FROM customers WHERE customer_id = @cust;
