# Role 1 hand-off — Ian Kariuki (APT3090 group project)

This file is for the rest of the group. It explains what my piece of the assignment is, what I've finished, how I verified it, and what's involved if you want to run it yourself, build on it, or just understand it before the Week 13 demo.

## The task

APT3090 (Cryptography and Network Security) has two parts, both group work, both demonstrated in Week 13:

- **Part 1 (15 marks):** 1024-bit RSA over TCP sockets, an Alice-and-Bob pair of programs.
- **Part 2 (20 marks):** a hosted, SSL-protected credit card vault on an AES-encrypted, 3NF MySQL database.

The five of us split the work one piece of each part per person. Mine (role 1) is:

- **Part 1:** Alice's key generation — producing the 512-bit primes p and q, the 1024-bit modulus n, phi, e and d, and showing them on screen.
- **Part 2:** the billing clerk's application pages — add a customer, store a card against that customer, list customers, and create then charge an invoice using the stored card.

Everything else (Alice's socket exchange and Bob's side for Part 1; login, AES scripts, database schema/views/grants, and hosting for Part 2) belongs to roles 2 through 5. I haven't touched any of it, only run it where I needed it running to test my own pieces end to end.

## What I've done

Both pieces are built, running, and verified with automated checks plus real screenshots — nothing here is just claimed, everything below was actually executed:

- `part1_rsa/rsa_core.py` run directly: prints p and q each at 512 bits, n at 1024 bits, phi, e = 65537, d, and a test message that encrypts and decrypts back to itself.
- `part1_rsa/test_part1.py`: ends in `ALL PASS` (checks the RSA text/block logic across single characters, Unicode, emoji, block-boundary lengths, and empty-input rejection).
- `part1_rsa/screenshots/p1-keygen.png`: Alice's window after clicking "1. Generate keys", with Bob's window listening, showing p, q, n, phi, e and d.
- `part2_vault/test_vault.py`: ends in `72/72 checks passed` — login security, every role's access rights (checked at both the app and the database level), the full billing-clerk workflow, confirmation that stored data really is encrypted at rest, and the audit trail.
- Seven screenshots in `part2_vault/screenshots/`, taken by actually driving the running app as the `clerk` user: adding a customer, the saved-customer confirmation, storing a card (`4242 4242 4242 4242`, `09/29`), the card list after saving, a new invoice with existing Pending invoices listed, that invoice after being charged (now Paid, with the card's last four digits), and a card number that fails the Luhn checksum being rejected.
- `REPORT_IAN_ROLE1.md`: my report-ready write-up for both parts, in prose, pointing at the screenshots above — this is what I'm sending to whoever compiles the final reports.

## How I did it

I didn't write this from scratch — I had an already-built kit (`part1_rsa/` + `part2_vault/`) covering the whole assignment, and my job was to run my two pieces of it, verify them properly, and produce real evidence rather than just assume they worked. Concretely:

1. Ran `rsa_core.py` and `test_part1.py` directly — pure Python, no dependencies beyond the standard library.
2. For the Alice/Bob screenshot, ran `bob_gui.py` and drove `alice_gui.py`'s "Generate keys" button, since both windows need to be up for the screenshot the brief asks for.
3. Installed MySQL locally (MariaDB, standing in for XAMPP — see below) and built the vault's database from `part2_vault/schema.sql` via `setup_db.py --seed`.
4. Ran `test_vault.py` against that database.
5. Started the Flask app (`app.py`) and drove it through a real browser, logged in as the `clerk` demo account, to produce the 7 screenshots.

## Things involved — the stack and how to reproduce it

**Part 1:** Python 3.9+, standard library only (`secrets` for randomness, `socket` for TCP), plus `tkinter` for the GUI windows.

**Part 2:** Flask + PyMySQL talking to MySQL 8 / MariaDB, with AES-256 encryption done inside the database itself (`AES_ENCRYPT`/`AES_DECRYPT`), salted SHA-2 password hashing, and one MySQL account per role so the database — not just the app — enforces who can do what.

**On MySQL/MariaDB versions — this matters for everyone:** the group is standardizing on XAMPP for MySQL. I tested against MariaDB 10.11 (what this environment installs, and a common XAMPP version too), which is *older* than the 11.2 cutoff where MariaDB supports the stronger default encryption mode (`AES_MODE=cbc`, a random IV per value). Below 11.2, the kit falls back to `AES_MODE=ecb` — still real AES-256, just without the per-value IV, meaning two identical values (e.g. two customers with the same card number) encrypt to identical ciphertext. This is a documented, intentional fallback, not a bug, but **everyone should check their own XAMPP's MariaDB version** (`mysql --version` or phpMyAdmin's front page) so we agree as a group on `cbc` or `ecb` before the demo — mixing modes between machines will make stored data unreadable if you move a database file between them.

**To run this yourself:**
```
cd part2_vault
python3 -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python3 make_env.py --db-root-password "<your MySQL/XAMPP root password>" --aes-mode ecb   # drop --aes-mode ecb if your MariaDB is 11.2+ / you're on real MySQL 8
python3 setup_db.py --seed
python3 test_vault.py                                  # expect 72/72 checks passed
python3 app.py                                          # http://127.0.0.1:5000
```
Demo logins land in `part2_vault/demo_credentials.txt` after `setup_db.py --seed` (gitignored — never committed, ask me or regenerate your own).

**What I didn't touch, and why it still runs:** Bob's side and Alice's socket-exchange steps (role 2/3), the login page and role-based menus (role 5), the database schema/views/grants (role 4), and the AES/password-hashing scripts (role 3) are all already in this repo because the kit implements the whole assignment — I ran them where needed to prove my own pieces work end to end, but the actual ownership and any changes to those pieces are on the role that owns them.

**Open item:** real public hosting with an SSL certificate (the brief's Phase 2(f)) isn't solved here — that's role 5's piece, or a separate decision later. This repo currently has an unused `render.yaml` left over from an earlier idea to host on Render; it's parked, not deleted, in case it's revisited.

Full code is in `part1_rsa/` and `part2_vault/` in this repo; the original assignment brief is `CLAUDE.md` at the repo root if anyone wants the full context on what's required and who owns what.
