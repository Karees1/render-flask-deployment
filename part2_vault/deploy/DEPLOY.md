# Hosting the vault with HTTPS (Ubuntu VPS + nginx + gunicorn + Let's Encrypt)

You need: a Linux server you control (Ubuntu 22.04/24.04), a domain name whose A record points to the
server's IP (Let's Encrypt validates the domain), and ports 80 and 443 open.

```bash
# 1. Packages
sudo apt update
sudo apt install -y nginx mysql-server python3-venv python3-pip snapd
sudo snap install --classic certbot && sudo ln -s /snap/bin/certbot /usr/bin/certbot

# 2. Put the app in /opt/vault (copy the part2_vault folder there), create a venv
sudo useradd -r -m vault
sudo mkdir -p /opt/vault && sudo cp -r part2_vault/* /opt/vault/ && sudo chown -R vault:vault /opt/vault
cd /opt/vault && sudo -u vault python3 -m venv venv && sudo -u vault venv/bin/pip install -r requirements.txt

# 3. Config + database (MySQL 8 root uses the socket on Ubuntu: run through sudo)
sudo -u vault venv/bin/python make_env.py --db-root-user root --db-root-password "<root pw>"
#    (set a root password first if needed:  sudo mysql -e "ALTER USER 'root'@'localhost' IDENTIFIED BY '<pw>'")
sudo -u vault venv/bin/python setup_db.py --seed         # prints demo logins into demo_credentials.txt
sudo sed -i 's/^FORCE_HTTPS=.*/FORCE_HTTPS=1/' /opt/vault/.env
sudo chmod 600 /opt/vault/.env

# 4. gunicorn as a service
sudo cp deploy/vault.service /etc/systemd/system/vault.service
sudo systemctl daemon-reload && sudo systemctl enable --now vault

# 5. nginx (edit the domain name in the file first)
sudo cp deploy/nginx-vault.conf /etc/nginx/sites-available/vault
sudo ln -s /etc/nginx/sites-available/vault /etc/nginx/sites-enabled/vault
sudo nginx -t && sudo systemctl reload nginx

# 6. The certificate (this edits the nginx file: adds 443 ssl + redirect from http)
sudo certbot --nginx -d vault.example.com

# 7. Renewal check (certificates last 90 days; certbot installs a timer that renews them)
sudo certbot renew --dry-run
```

Check from your own computer: open `https://your-domain` (padlock), then
`curl -sI https://your-domain/login` should show `Strict-Transport-Security` and a `Secure` session cookie.
Screenshot the padlock > certificate details for the report.

If the host allows only ONE MySQL account (typical shared hosting): create `.env` with
`python3 make_env.py --single-account ...` (DB_ROLE_ACCOUNTS=0). The app still enforces roles in code
and views, but the MySQL-level GRANT separation is then not available. Say so in the report.

If MySQL is MariaDB older than 11.2: `--aes-mode ecb` (the legacy mode) and use `aes_examples_legacy_ecb.sql`.
