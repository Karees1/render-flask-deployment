"""
Alice (GUI) - APT3090 Part 1.

Alice generates the RSA key pair, sends the PUBLIC key to Bob over TCP when
"Send" is clicked, then listens for Bob's ciphertext and decrypts it with her
PRIVATE key.

Usage:  python3 alice_gui.py              (Bob on this computer)
        python3 alice_gui.py 192.168.1.20  (Bob on another computer)
Start bob_gui.py first.
"""

import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

import rsa_core
import rsa_text
from tcp_utils import send_line, serve_forever


class AliceApp:
    def __init__(self, root, bob_host="127.0.0.1", bob_port=5001, listen_port=5002):
        self.root = root
        self.keys = None
        self.received = []                 # decrypted messages (tests read this)
        self.listen_port = listen_port
        self.q = queue.Queue()             # worker threads -> GUI thread

        root.title("Alice - key owner and receiver")
        root.geometry("920x640")

        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Bob host:").grid(row=0, column=0, sticky="w")
        self.host_var = tk.StringVar(value=bob_host)
        ttk.Entry(top, textvariable=self.host_var, width=24).grid(row=0, column=1, padx=4)
        ttk.Label(top, text="Bob port:").grid(row=0, column=2, sticky="w")
        self.port_var = tk.StringVar(value=str(bob_port))
        ttk.Entry(top, textvariable=self.port_var, width=8).grid(row=0, column=3, padx=4)
        ttk.Label(top, text=f"Alice listens on port {listen_port}").grid(row=0, column=4, padx=14)

        buttons = ttk.Frame(root, padding=(8, 0))
        buttons.pack(fill="x")
        self.gen_btn = ttk.Button(buttons, text="1. Generate keys", command=self.on_generate)
        self.gen_btn.pack(side="left", padx=(0, 8))
        self.send_btn = ttk.Button(buttons, text="2. Send public key to Bob",
                                   command=self.on_send_key, state="disabled")
        self.send_btn.pack(side="left")

        self.log_box = ScrolledText(root, wrap="word", font=("Courier", 10), state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=8, pady=8)

        self._start_listener()
        self.log(f"Alice ready. Listening for Bob's ciphertext on port {listen_port}.")
        root.after(100, self.poll)

    # ---------- helpers ----------
    def log(self, text):
        stamp = time.strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{stamp}] {text}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _start_listener(self):
        def run():
            try:
                serve_forever(self.listen_port,
                              lambda line, addr: self.q.put(("cipher", line, addr)))
            except OSError as err:
                self.q.put(("log", f"Cannot listen on port {self.listen_port}: {err}"))
        threading.Thread(target=run, daemon=True).start()

    # ---------- button handlers ----------
    def on_generate(self):
        self.gen_btn.configure(state="disabled")
        self.log("Generating two 512-bit primes (this takes a moment)...")

        def work():
            self.q.put(("keys", rsa_core.generate_keypair()))
        threading.Thread(target=work, daemon=True).start()

    def on_send_key(self):
        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get())
        except ValueError:
            self.log("Bob's port must be a number.")
            return
        line = f"{self.keys['n']},{self.keys['e']}"

        def work():
            try:
                send_line(host, port, line)
                self.q.put(("log", f"Public key (n, e) sent to Bob at {host}:{port}."))
            except OSError as err:
                self.q.put(("log", f"Could not reach Bob at {host}:{port}: {err}. Is bob_gui.py running?"))
        threading.Thread(target=work, daemon=True).start()

    # ---------- GUI-thread event loop ----------
    def poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                if item[0] == "keys":
                    self.on_keys(item[1])
                elif item[0] == "cipher":
                    self.on_cipher(item[1], item[2])
                else:
                    self.log(item[1])
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def on_keys(self, k):
        self.keys = k
        self.log(f"p ({k['p'].bit_length()} bits, private) = {k['p']}")
        self.log(f"q ({k['q'].bit_length()} bits, private) = {k['q']}")
        self.log(f"n = p*q ({k['n'].bit_length()} bits, PUBLIC) = {k['n']}")
        self.log(f"phi = (p-1)(q-1) (private) = {k['phi']}")
        self.log(f"e (PUBLIC) = {k['e']}")
        self.log(f"d (private) = {k['d']}")
        self.log("Keys ready. Click 'Send public key to Bob'.")
        self.send_btn.configure(state="normal")

    def on_cipher(self, line, addr):
        if self.keys is None:
            self.log("Ciphertext arrived before keys were generated; ignoring it.")
            return
        blocks = line.count(",") + 1
        self.log(f"Ciphertext received from {addr[0]} ({blocks} block(s)): {line}")
        try:
            text = rsa_text.decrypt_text(line, self.keys["d"], self.keys["n"])
        except Exception as err:
            self.log(f"Could not decrypt that message: {err}")
            return
        self.received.append(text)
        self.log(f"Decrypted plaintext (M = C^d mod n): {text}")


if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    window = tk.Tk()
    AliceApp(window, bob_host=host)
    window.mainloop()
