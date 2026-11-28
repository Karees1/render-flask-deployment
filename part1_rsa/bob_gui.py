"""
Bob (GUI) - APT3090 Part 1.

Bob waits for Alice's PUBLIC key, then encrypts whatever the user types with it
and sends the ciphertext to Alice over TCP when "Send" is clicked.

Usage:  python3 bob_gui.py                (Alice on this computer)
        python3 bob_gui.py 192.168.1.10   (Alice on another computer)
Start this FIRST, then alice_gui.py.
"""

import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

import rsa_text
from tcp_utils import send_line, serve_forever


class BobApp:
    def __init__(self, root, alice_host="127.0.0.1", alice_port=5002, listen_port=5001):
        self.root = root
        self.public_key = None             # (n, e) once Alice's key arrives
        self.sent_ok = 0                   # messages delivered (tests read this)
        self.listen_port = listen_port
        self.q = queue.Queue()

        root.title("Bob - sender")
        root.geometry("920x640")

        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Alice host:").grid(row=0, column=0, sticky="w")
        self.host_var = tk.StringVar(value=alice_host)
        ttk.Entry(top, textvariable=self.host_var, width=24).grid(row=0, column=1, padx=4)
        ttk.Label(top, text="Alice port:").grid(row=0, column=2, sticky="w")
        self.port_var = tk.StringVar(value=str(alice_port))
        ttk.Entry(top, textvariable=self.port_var, width=8).grid(row=0, column=3, padx=4)
        ttk.Label(top, text=f"Bob listens on port {listen_port}").grid(row=0, column=4, padx=14)

        msg = ttk.Frame(root, padding=(8, 0))
        msg.pack(fill="x")
        ttk.Label(msg, text="Plaintext:").pack(side="left")
        self.msg_var = tk.StringVar()
        self.msg_entry = ttk.Entry(msg, textvariable=self.msg_var)
        self.msg_entry.pack(side="left", fill="x", expand=True, padx=6)
        self.send_btn = ttk.Button(msg, text="Send (encrypt and send to Alice)",
                                   command=self.on_send, state="disabled")
        self.send_btn.pack(side="left")

        self.log_box = ScrolledText(root, wrap="word", font=("Courier", 10), state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=8, pady=8)

        self._start_listener()
        self.log(f"Bob ready. Waiting for Alice's public key on port {listen_port}.")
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
                              lambda line, addr: self.q.put(("pubkey", line, addr)))
            except OSError as err:
                self.q.put(("log", f"Cannot listen on port {self.listen_port}: {err}"))
        threading.Thread(target=run, daemon=True).start()

    # ---------- button handler ----------
    def on_send(self):
        text = self.msg_var.get()
        if not text:
            self.log("Type a message first.")
            return
        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get())
        except ValueError:
            self.log("Alice's port must be a number.")
            return
        n, e = self.public_key
        cipher = rsa_text.encrypt_text(text, e, n)         # C = M^e mod n, per block
        blocks = cipher.count(",") + 1
        self.log(f"Plaintext: {text}")
        self.log(f"Ciphertext ({blocks} block(s)): {cipher}")

        def work():
            try:
                send_line(host, port, cipher)
                self.q.put(("sent", f"Ciphertext sent to Alice at {host}:{port}."))
            except OSError as err:
                self.q.put(("log", f"Could not reach Alice at {host}:{port}: {err}. Is alice_gui.py running?"))
        threading.Thread(target=work, daemon=True).start()
        self.msg_var.set("")

    # ---------- GUI-thread event loop ----------
    def poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                if item[0] == "pubkey":
                    self.on_pubkey(item[1], item[2])
                elif item[0] == "sent":
                    self.sent_ok += 1
                    self.log(item[1])
                else:
                    self.log(item[1])
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def on_pubkey(self, line, addr):
        try:
            n_text, e_text = line.split(",")
            self.public_key = (int(n_text), int(e_text))
        except ValueError:
            self.log("Received something that is not a public key; ignoring it.")
            return
        n, e = self.public_key
        self.log(f"Public key received from {addr[0]}:{addr[1]}")
        self.log(f"n ({n.bit_length()} bits) = {n}")
        self.log(f"e = {e}")
        self.log("Type a message and click Send.")
        self.send_btn.configure(state="normal")


if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    window = tk.Tk()
    BobApp(window, alice_host=host)
    window.mainloop()
