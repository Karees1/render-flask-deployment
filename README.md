# APT3090 project kit: RSA over TCP (Part 1) + Credit Card Vault (Part 2)

Everything here was built and tested already. The physical session is: install, run, screenshot, write up.
Follow the playbook document for the full runbook, expected outputs, report outlines and demo script.

## Part 1: RSA over TCP  (folder part1_rsa, needs only Python 3.9+; the GUI needs tkinter)
    python3 rsa_core.py          # key generation demo (p, q, n, e, d, encrypt/decrypt)
    python3 test_part1.py        # logic tests (all should print PASS)
    python3 bob.py               # terminal 1: Bob waits for Alice's public key (port 5001)
    python3 alice.py             # terminal 2: Alice makes keys and sends the public key (key exchange only; the GUIs do the full round trip)
    python3 bob_gui.py           # GUI versions: start Bob first, then
    python3 alice_gui.py [bob-ip]   # (two computers: pass Bob's IP address)
Optional GUI self-test (needs a display; run both at the same time): `python3 test_gui_driver.py bob` and `python3 test_gui_driver.py alice`.
Linux: `sudo apt install python3-tk` if tkinter is missing. Windows/macOS Python installers include it.

## Part 2: Credit Card Vault  (folder part2_vault)
    python3 -m venv venv && source venv/bin/activate        # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    python3 make_env.py --db-root-password "<MySQL root password>"   # writes .env (random keys)
    python3 setup_db.py --seed                                       # builds DB, accounts, demo data
    python3 test_vault.py                                            # expect: 72/72 checks passed
    python3 app.py                                                   # http://127.0.0.1:5000
    python3 make_cert.py && python3 run_https.py                     # https://127.0.0.1:5443 (self-signed)
Demo logins are written to demo_credentials.txt by setup_db.py --seed.
MariaDB older than 11.2 (XAMPP): add `--aes-mode ecb` to make_env.py.
Insert/retrieve scripts for the report: aes_examples.sql (MySQL 8) or aes_examples_legacy_ecb.sql.
Hosting with a real certificate: deploy/DEPLOY.md.

Never commit or share .env or demo_credentials.txt (the .gitignore already excludes them).
