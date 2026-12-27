"""The window: three numbered steps, each with a tick when done. All logic is in workflow.py."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk

from .workflow import Workflow

DEFAULT_SERVER = "10.10.10.105"
OK, WAIT, TODO = "✔", "…", "•"


class App(tk.Tk):
    def __init__(self, workflow: Workflow | None = None) -> None:
        super().__init__()
        self.wf = workflow or Workflow()
        self.title("YouTube Music login for Music Assistant")
        self.geometry("580x700")
        self.minsize(540, 660)
        pad = {"padx": 12, "pady": 4}

        # ---- step 1 ----
        self.s1 = self._section("1. Music Assistant")
        self.server_var = tk.StringVar(value=self.wf.server or DEFAULT_SERVER)
        self.user_var = tk.StringVar(value=self.wf.store.get("username", ""))
        self.pass_var = tk.StringVar()
        self.s1_form = ttk.Frame(self.s1)
        self.s1_form.pack(fill="x", **pad)
        for r, (label, var, secret) in enumerate([
            ("Address", self.server_var, False), ("Username", self.user_var, False), ("Password", self.pass_var, True)]):
            ttk.Label(self.s1_form, text=label, width=10).grid(row=r, column=0, sticky="w")
            ttk.Entry(self.s1_form, textvariable=var, show="*" if secret else "", width=34).grid(row=r, column=1, sticky="we")
        self.connect_btn = ttk.Button(self.s1_form, text="Connect", command=self.on_connect)
        ttk.Label(self.s1_form, text="Just the IP is fine, e.g. 10.10.10.105 (port 8095 is added for you)",
                  foreground="#555555").grid(row=3, column=1, sticky="w")
        self.connect_btn.grid(row=4, column=1, sticky="w", pady=4)
        self.s1_state = ttk.Label(self.s1_form, text="", wraplength=380, foreground="#b00020")
        self.s1_state.grid(row=5, column=1, sticky="w")
        self.s1_done = ttk.Frame(self.s1)
        self.s1_done_label = ttk.Label(self.s1_done, text="")
        self.s1_done_label.pack(side="left")
        ttk.Button(self.s1_done, text="Change", command=self.on_change_server).pack(side="left", padx=8)

        # ---- step 2 ----
        self.s2 = self._section("2. Use the YouTube session you're already signed in with")
        self.s2_help = ttk.Label(
            self.s2, wraplength=500, justify="left",
            text="One time only: add the small helper extension to Chrome. After that it shares the YouTube "
                 "session Chrome already has. No second sign-in.\n"
                 "In Chrome: turn on Developer mode (top right), click Load unpacked, and choose the folder "
                 "that opens.")
        self.s2_help.pack(anchor="w", **pad)
        row2 = ttk.Frame(self.s2)
        row2.pack(anchor="w", **pad)
        ttk.Button(row2, text="Show extension folder", command=self.on_show_extension).pack(side="left")
        ttk.Button(row2, text="Open Chrome extensions page", command=self.on_open_extensions).pack(side="left", padx=8)
        self.s2_state = ttk.Label(self.s2, text=f"{WAIT} Waiting for Chrome to report a YouTube session...")
        self.s2_state.pack(anchor="w", **pad)
        self.signin_btn = ttk.Button(self.s2, text="No extension? Use a separate sign-in window instead",
                                     command=self.on_open)
        self.signin_btn.pack(anchor="w", **pad)

        # ---- step 3 ----
        self.s3 = self._section("3. Send to Music Assistant")
        self.label_var = tk.StringVar(value=self.wf.store.get("account_label", ""))
        self.label_row = ttk.Frame(self.s3)
        ttk.Label(self.label_row, text="Account name (first time only)").pack(side="left")
        ttk.Entry(self.label_row, textvariable=self.label_var, width=28).pack(side="left", padx=6)
        self.label_row.pack(anchor="w", **pad)
        row = ttk.Frame(self.s3)
        row.pack(anchor="w", **pad)
        self.send_btn = ttk.Button(row, text="Send to Music Assistant", command=self.on_send)
        self.send_btn.pack(side="left")
        ttk.Button(row, text="Check status", command=self.on_status).pack(side="left", padx=8)
        self.auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.s3, text="Keep Music Assistant updated automatically while this window is open",
                        variable=self.auto_var, command=self.on_auto_toggle).pack(anchor="w", **pad)
        self.s3_state = ttk.Label(self.s3, text="", wraplength=500)
        self.s3_state.pack(anchor="w", **pad)

        self._results: queue.Queue = queue.Queue()
        self.wf.start_receiver()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._shown_auto = None
        self.after(100, self._drain)
        self.refresh_step1()
        self.after(1500, self.poll_signin)

    # ---- helpers -------------------------------------------------------------------------
    def _section(self, title: str) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(self, text=title)
        frame.pack(fill="x", padx=12, pady=8)
        return frame

    def run_bg(self, work, done) -> None:
        """Run work() off the UI thread, then done(result) on it."""
        def target():
            try:
                result = work()
            except Exception as err:  # never let the window die silently
                result = err
            self._results.put((done, result))  # Tk is only touched from the main thread
        threading.Thread(target=target, daemon=True).start()

    def _drain(self) -> None:
        try:
            while True:
                done, result = self._results.get_nowait()
                done(result)
        except queue.Empty:
            pass
        self.after(100, self._drain)

    def show(self, label: ttk.Label, result) -> None:
        if isinstance(result, Exception):
            label.config(text=f"Error: {result}")
            return
        label.config(text=f"{OK if result.ok else '!'} {result.message}")

    # ---- step 1 --------------------------------------------------------------------------
    def refresh_step1(self) -> None:
        if self.wf.is_connected():
            self.s1_form.pack_forget()
            self.s1_done_label.config(text=f"{OK} Connected to {self.wf.server}")
            self.s1_done.pack(anchor="w", padx=12, pady=6)
        else:
            self.s1_done.pack_forget()
            self.s1_form.pack(fill="x", padx=12, pady=4)

    def on_connect(self) -> None:
        self.connect_btn.config(state="disabled")
        self.s1_state.config(text="")
        url, user, pw = self.server_var.get(), self.user_var.get().strip(), self.pass_var.get()
        self.run_bg(lambda: self.wf.connect(url, user, pw), self.after_connect)

    def after_connect(self, result) -> None:
        self.connect_btn.config(state="normal")
        self.pass_var.set("")  # never keep the password around
        if not isinstance(result, Exception) and result.ok:
            self.wf.store.set("username", self.user_var.get().strip())
            self.refresh_step1()
        else:
            self.s1_state.config(text=str(result) if isinstance(result, Exception) else result.message)

    def on_change_server(self) -> None:
        self.wf.disconnect()
        self.refresh_step1()

    # ---- step 2 --------------------------------------------------------------------------
    def on_show_extension(self) -> None:
        import os, subprocess, sys  # noqa: E401, PLC0415
        try:
            folder = self.wf.extension_folder()
        except OSError as err:
            self.s2_state.config(text=f"Error: {err}")
            return
        self.clipboard_clear()
        self.clipboard_append(str(folder))  # so you can paste it into Chrome's folder picker
        self.s2_state.config(text=f"{OK} Folder opened (its path is also on your clipboard): {folder}")
        if sys.platform == "win32":
            os.startfile(folder)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", str(folder)])  # noqa: S603, S607

    def on_open_extensions(self) -> None:
        from . import browser  # noqa: PLC0415
        if not browser.open_extensions_page():
            self.s2_state.config(text="Chrome was not found. Open chrome://extensions in your browser yourself.")

    def on_open(self) -> None:
        self.run_bg(self.wf.open_signin_window, lambda r: self.show(self.s2_state, r))

    def poll_signin(self) -> None:
        def done(signed_in):
            if signed_in is True:
                self.s2_state.config(text=f"{OK} Chrome is signed in to YouTube. Ready to send.")
            auto = self.wf.last_auto
            if auto is not None and auto is not self._shown_auto:
                self._shown_auto = auto
                self.show(self.s3_state, auto)
            self.after(3000, self.poll_signin)
        self.run_bg(self.wf.signin_state, done)

    # ---- step 3 --------------------------------------------------------------------------
    def on_send(self) -> None:
        self.send_btn.config(state="disabled")
        self.s3_state.config(text=f"{WAIT} Sending...")
        label = self.label_var.get().strip() or None
        self.run_bg(lambda: self.wf.send(label), self.after_send)

    def after_send(self, result) -> None:
        self.send_btn.config(state="normal")
        self.show(self.s3_state, result)

    def on_auto_toggle(self) -> None:
        self.wf.auto_send = self.auto_var.get()

    def on_close(self) -> None:
        self.wf.receiver.stop()
        self.destroy()

    def on_status(self) -> None:
        self.s3_state.config(text=f"{WAIT} Checking...")
        self.run_bg(self.wf.check_status, lambda r: self.show(self.s3_state, r))


def main() -> None:
    App().mainloop()
