# APT3090 project brief for Claude Code

27 November 2026 · Ian Kariuki

This brief tells Claude Code what the APT3090 assignment requires, which part is Ian's, and what finished looks like.

## End goal

At the Week 13 demonstration the group must show two working systems and hand in two reports: an Alice and Bob program pair that runs 1024-bit RSA over TCP (Part 1, 15 marks), and a hosted, SSL-protected credit card vault with an AES-encrypted 3NF database (Part 2, 20 marks). Ian Kariuki owns role 1 of 5: Alice's key generation for Part 1, and the data-entry pages of the vault for Part 2.

Ian's role is finished when all four of these are true:

- Alice's key generation produces two 512-bit primes p and q, a 1024-bit n, (p-1)(q-1), e and d, using a secure random source and prime certainty 50, and this is shown on screen and in a screenshot.
- Logged in as the billing clerk, Ian can add a customer, store that customer's card once, list customers, create an invoice, and charge that invoice using the stored card, and each step has a screenshot.
- The automated checks pass: `test_part1.py` ends in `ALL PASS` and `test_vault.py` ends in `72/72 checks passed`.
- Ian's short report section for each part, with its screenshots, has been sent to roles 2 and 5, who compile the two reports.

Source of every requirement below: the assignment PDF `RSA_AND_CREDIT_CARD_VAULT_-_SEMESTER_PROJECT_SS26.pdf` (APT3090 Cryptography and Network Security, Spring 2026), read in full on 27 November 2026. It is three pages.

## What the assignment requires

The brief has two parts. Both are group projects, both are demonstrated in Week 13, and each ends in a written report.

### Part 1: RSA over TCP (15 marks)

**Purpose.** Write a program that implements RSA with a 1024-bit key, then use an Alice and Bob application over TCP sockets to show encryption and decryption. The brief says to read about TCP client and server sockets in Java or Python, so either language is allowed.

**Method.** Alice generates the key pair, sends the public key to Bob over a socket, then decrypts the ciphertext Bob sends back. Bob uses the public key to encrypt a message and sends the ciphertext to Alice. The primes p and q must come from a random-number program. The equations are C = M^e mod n to encrypt and M = C^d mod n to decrypt.

**In Alice (5 steps)**

1. Generate p as a 512-bit prime with prime certainty 1 - 1/2^50, using a secure random generator (the brief names Java's BigInteger and SecureRandom), then generate q the same way.
2. Calculate n = p x q and (p-1)(q-1).
3. When the user clicks Send, create a TCP socket to a given hostname and port and send the public key to Bob.
4. Create a server socket that waits for Bob and receives the ciphertext.
5. Read the ciphertext c from the socket and calculate the plaintext m using d.

**In Bob (2 steps)**

1. Create a server socket that waits for Alice and receives the public key.
2. When the user types a plaintext and clicks Send, calculate the ciphertext from the public key (n, e) with modPow. The brief's sentence for this step stops mid-way at the word "Create", so its ending is missing in the original PDF.

**Deliverables.** A lab report that captures the source code and sample output, and a project demonstration in Week 13.

### Part 2: Credit Card Vault (20 marks)

**Phase 1 (design)**

1. A merchant must store customers' credit card details. A customer's card is collected once and kept in the vault, and later invoices reuse the stored card.
2. Identify which information is sensitive, which is confidential and which is public.
3. Identify user access levels: who may Select, Insert, Delete and Update.
4. Provide a schema showing the relationship of the tables in third normal form (3NF).

**Phase 2 (build)**

1. Create the database according to the 3NF design.
2. Write scripts that insert and retrieve sensitive, confidential and public information using the AES_ENCRYPT and AES_DECRYPT functions.
3. The application is entered with a username and password for different types of users, and the password is hashed with SHA-2.
4. Create at least three views.
5. Different types of authenticated users access the database according to their privilege level.
6. Host the application and install an SSL certificate.
7. Prepare a final project report that captures the important source code functions, sample input forms and the backend structure of the database. In the brief this item comes after (f) but is also lettered (e), the same letter as the privileges item.

**Deliverable.** The final report, and a project demonstration in Week 13.

## Ian's role: role 1

The group of five split the work so that everyone has one Part 1 piece and one Part 2 piece. Ian has role 1, Key generation plus web app pages. The split below is the one the group proposed and Ian is working to; the letters are the brief's Phase 2 letters.

| Role | Part 1 piece | Part 2 piece |
| --- | --- | --- |
| 1 (Ian) | Alice steps 1 and 2: key generation | The application pages: add a customer, save a card, list customers, invoice using the stored card |
| 2 | Alice steps 3 to 5: send the public key, wait for the ciphertext, decrypt with d | (e) test each user type sees only what it should; compile the final Part 2 report |
| 3 | Bob steps 1 and 2: receive the key, encrypt with modPow, send the ciphertext | (b) AES scripts, (c) SHA-2 password hashing, (e) user permissions |
| 4 | Run Alice and Bob on two laptops and capture the sample output | Phase 1 (b), (c), (d); Phase 2 (a) build the database, (d) three views |
| 5 | Compile the Part 1 lab report and the Week 13 demo plan | (f) host the app and install the SSL certificate, (c) login and logout pages and menus that change by user type |

Everyone also writes a short section on their own piece and sends it to the report compilers, roles 2 and 5. The group's day-1 call agrees the ports and message format (roles 2 and 3), the table and column names (role 4, shared in the SQL file) and the hosting type (roles 3 and 5).

### Exactly what Ian must deliver

**Part 1, Alice steps 1 and 2.**

1. Generate p and q, each a 512-bit prime with certainty 50 from a secure random source.
2. Calculate n = p x q, (p-1)(q-1), the public exponent e, and the private exponent d.
3. Show these values in Alice's window, and take a screenshot as the sample output.

**Part 2, the application pages.** Four pages for the billing clerk: add a customer, store a card once per customer, list customers, and create an invoice that uses the stored card, with a charge action that marks it Paid or Failed. Screenshots of these forms are the "sample input forms" the brief asks the final report to contain.

**Hand-over.** Ian's report text and screenshots go to roles 2 and 5. The key-generation screenshot goes to roles 2 and 3 early, because Alice's later steps and Bob's steps build on it.

### Boundaries

- Alice's steps 3 to 5 sit in the same file as step 1 and 2 (`alice_gui.py`) but belong to role 2. Bob's code belongs to role 3. Change them only after telling those roles.
- Login, logout and the role-based menus are role 5's. The database design, grants and views are role 4's. AES scripts, password hashing and permissions are role 3's. They exist in the kit so everything runs, and Ian's screenshots will show them.
- Table and column names in `schema.sql` are the shared contract. Do not rename them without telling roles 3 and 4.

## What already exists in the kit

The kit `apt3090_kit` already implements every requirement except hosting and the written reports, so Claude Code's job is to run, verify, explain and adjust it, not to rebuild it. It has two folders, `part1_rsa` (Python 3.9+, tkinter) and `part2_vault` (Flask, PyMySQL, MySQL 8), plus a `README.md` with the run order.

| Requirement | Where it lives | Owner |
| --- | --- | --- |
| Alice 1 and 2: 512-bit primes, n, (p-1)(q-1), e, d | `part1_rsa/rsa_core.py` (`is_probable_prime`, `generate_prime`, `generate_keypair`), shown by the *1. Generate keys* button in `alice_gui.py` | Ian |
| Alice 3 to 5: send key, receive ciphertext, decrypt | `alice_gui.py`; terminal version `alice.py` covers only the key exchange | Role 2 |
| Bob 1 and 2: receive key, encrypt, send | `bob_gui.py`; terminal version `bob.py` only receives the key | Role 3 |
| Long messages across several RSA blocks | `rsa_text.py` | Shared |
| Socket helpers | `tcp_utils.py` (Bob listens on port 5001, Alice on 5002) | Shared |
| Phase 1 (b) to (d): data classes, access levels, 3NF | Classification comments at the top of `schema.sql`, the tables and the `GRANT` lines | Role 4 |
| Phase 2 (a): database | `schema.sql` and `setup_db.py` | Role 4 |
| Phase 2 (b): AES insert and retrieve | `aes_examples.sql` (and a legacy ECB version); the app's `enc` and `dec` in `vault.py` | Role 3 |
| Phase 2 (c): login and SHA-2 hashing | `/login` in `app.py`, `hash_password` and `verify_login` in `vault.py` (salted `SHA2`) | Roles 3 and 5 |
| Phase 2 (d): three views | `v_public_overview`, `v_invoice_details`, `v_card_summary`, `v_audit_trail` in `schema.sql` | Role 4 |
| Phase 2 (e): privileges per user type | One MySQL account per role in `schema.sql`, the `access()` decorator in `app.py` | Roles 2 and 3 |
| Phase 2 (f): host and SSL | `deploy/` files and `run_https.py` | Role 5 |
| Application pages (Ian) | Routes `/customers`, `/customers/new`, `/cards`, `/cards/new`, `/invoices`, `/invoices/new`, `/invoices/<id>/charge` in `app.py`; templates `customers.html`, `cards.html`, `invoices.html`; functions `add_customer`, `list_customers`, `add_card`, `create_invoice`, `charge_invoice` in `vault.py` | Ian |

**Verified.** Checked in a test sandbox on 20 November 2026: `test_part1.py` ends in `ALL PASS`; the Alice and Bob window test passes when both run at once; `test_vault.py` ends in `72/72 checks passed` on MySQL 8 in both AES modes, using Flask's test client against a real database; the local HTTPS run sets a `Secure` cookie and an HSTS header.

**Not verified.** The pages and windows have not been looked at as rendered images. Nothing has run on Windows, on MariaDB or XAMPP, or on two separate computers. No real hosting or Let's Encrypt certificate exists yet, only a self-signed local one. No report has been written.

**Design facts Claude Code must not contradict.** Only the billing clerk can enter customers, cards and invoices. The admin sees customer references, not data. The card's security code is never stored. Charging an invoice is a simulation that marks it Paid or Failed. The AES keys live in `.env`, which is never committed.

## Rules for Claude Code

Work on Ian's role only, keep changes small, and explain each change in plain words, because Ian has to present and defend this work himself at the Week 13 demo.

**How Ian wants to work**

- Explain rather than ask. Ian asked for fewer questions and more explanations; make the sensible choice, say which one you made, and ask only when a wrong guess would be expensive to undo.
- No mentor or teaching mode and no content overload: short, direct answers. When Ian asks for a line-by-line explanation of code, give it in full.
- After every change, say what changed, why, and how to see it working, in a form Ian can repeat to the lecturer.
- Be straight about problems. If a test fails or something was not run, say so; never report a result you did not see.

**Scope and constraints**

- Read this brief and the kit's `README.md` before editing anything.
- Stay inside the boundaries in the role section: do not edit Alice's steps 3 to 5, Bob's code, login, grants, views or `schema.sql` names without telling Ian, who will tell the role owners.
- Keep the stack: Python 3, tkinter for the RSA windows, Flask and PyMySQL for the vault, MySQL 8 with AES-256-CBC. Add no new frameworks.
- Keep the brief's rules satisfied: 512-bit primes with certainty 50 from a secure random source, a 1024-bit n, `AES_ENCRYPT` and `AES_DECRYPT` for stored data, salted SHA-2 for passwords, at least three views, per-role privileges.
- Never commit, print or send `.env`, `demo_credentials.txt` or anything in `certs/`. The `.gitignore` already excludes them.
- `python3 setup_db.py --reset` drops the `card_vault` database and its four MySQL accounts, then rebuilds them. Say so before running it.
- Run the relevant test after each change: `test_part1.py` for Part 1, `test_vault.py` for Part 2. Both must still pass.

**Environment.** Ian's operating system and MySQL version are not recorded here. Check them first (`python --version`, `mysql --version`) and use `python` or `python3` and the right activate command to match.

## Definition of done

Ian's role is complete when every box below is ticked. Nothing is ticked yet because the current state is not recorded here; Ian ticks each box as he proves it.

**Part 1: key generation**

- [ ] `python3 rsa_core.py` prints p (512 bits), q (512 bits), n (1024 bits), phi, `e = 65537` and d, then a test message that encrypts and decrypts back to itself.
- [ ] `python3 test_part1.py` ends in `ALL PASS`.
- [ ] With `bob_gui.py` running, Alice's window shows p, q, n, phi, e and d after *1. Generate keys*, and the screenshot is saved as `p1-keygen.png`.
- [ ] Ian can explain out loud why phi stays secret, why p and q must differ, and why certainty 50 means 25 Miller-Rabin rounds.

**Part 2: application pages, logged in as `clerk`**

- [ ] `python3 setup_db.py --seed` ends with `Demo data ready.` and `python3 test_vault.py` ends with `72/72 checks passed`.
- [ ] `python3 app.py` runs and `http://127.0.0.1:5000` accepts the clerk login from `demo_credentials.txt`.
- [ ] Seven screenshots are saved with numbered names: the add-customer form filled in; the customers page after saving with the message "Customer saved (encrypted)."; the store-a-card form filled in with `4242 4242 4242 4242` and expiry `09/29`; the cards page after saving; the new-invoice form filled in with the Pending row listed; the same invoice after the charge button, showing Paid and the card's last four digits; and, optionally, a made-up card number rejected.
- [ ] Ian can explain what happens to a value between the form and the database: validated, passed as a parameter, encrypted with AES under a random IV, stored, and logged.

**Report and hand-over**

- [ ] Ian has written about one page for each part in his own words, as flowing prose, covering what the piece does and why, pointing to the screenshots.
- [ ] The key-generation screenshot has gone to roles 2 and 3, and the text plus all screenshots to roles 2 and 5.
- [ ] Ian has agreed with the group to use this kit as the shared base, or the group's own code matches the table and column names in `schema.sql`.

## Open items to confirm

These facts are not in the assignment PDF or are not recorded anywhere Claude can see. Claude Code should not guess them; it should flag them to Ian when they matter.

- **Bob's second step is cut off.** The PDF's sentence ends at the word "Create". The kit assumes the obvious reading from the Method paragraph, that Bob sends the ciphertext back to Alice. Confirm with the lecturer if the group wants certainty.
- **Language.** The PDF allows Java or Python but describes Java classes (`BigInteger`, `SecureRandom`, `ServerSocket`, `modPow`). The kit uses their Python equivalents (`secrets`, `pow(m, e, n)`, `socket`). Confirm the whole group is using Python.
- **The role split is the group's own proposal,** not part of the brief. Confirm every role holder accepted it, and whether the group will use this kit as the shared base.
- **Report format.** The PDF lists no headings or marking scheme for either report. Check with the lecturer before the compilers (roles 2 and 5) fix the layout.
- **Course rules on generated code.** The PDF says nothing on this. Ian should check the course's policy and be able to explain every line he presents.
- **Week 13 date.** The PDF gives no date or format for the demonstration.
- **Hosting.** No host has been chosen. PythonAnywhere's free tier gives MySQL only to accounts created before 15 January 2026 ([Kinds of databases](https://help.pythonanywhere.com/pages/KindsOfDatabases/), checked 20 November 2026), so a new free account will not work for the vault.
- **Ian's laptop.** Operating system and MySQL version are unknown.
- **Progress as of 27 November.** The group's internal target was 1 am on 27 November. Whether Ian's role met it is not recorded; Ian should tick the boxes in the definition of done to show where things stand.

Sources: the assignment PDF `RSA_AND_CREDIT_CARD_VAULT_-_SEMESTER_PROJECT_SS26.pdf` (all requirements), the project kit `apt3090_kit` (what exists), and [PythonAnywhere: Kinds of databases](https://help.pythonanywhere.com/pages/KindsOfDatabases/) (hosting caveat).
