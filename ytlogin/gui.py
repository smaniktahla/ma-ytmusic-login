"""The window: three numbered steps, each with a tick when done, plus an activity log.
All logic is in workflow.py."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

from . import browser, discovery
from .tray import Tray
from .workflow import Workflow

OK, WAIT = "✔", "…"


class App(tk.Tk):
    def __init__(self, workflow: Workflow | None = None, tray_factory=Tray) -> None:
        super().__init__()
        self._tray_factory = tray_factory
        self._tray = None
        self.wf = workflow or Workflow()
        self.title("YouTube Music login for Music Assistant")
        self.geometry("640x860")
        self.minsize(600, 780)
        pad = {"padx": 12, "pady": 4}

        # ---- activity log (packed first, at the bottom, so it keeps its space) ----
        self.logbox = ttk.LabelFrame(self, text="What's happening")
        self.logbox.pack(side="bottom", fill="both", expand=True, padx=12, pady=6)
        self.log_text = tk.Text(self.logbox, height=6, wrap="word", state="disabled", background="#fafafa")
        self.log_text.pack(fill="both", expand=True, padx=8, pady=6)


        # ---- step 1 ----
        self.s1 = self._section("Step 1 of 3:  Connect to Music Assistant")
        self.server_var = tk.StringVar(value=self.wf.server)
        self.user_var = tk.StringVar(value=self.wf.store.get("username", ""))
        self.pass_var = tk.StringVar()
        self.s1_form = ttk.Frame(self.s1)
        self.s1_form.pack(fill="x", **pad)
        for r, (label, var, secret) in enumerate([
            ("Address", self.server_var, False), ("Username", self.user_var, False), ("Password", self.pass_var, True)]):
            ttk.Label(self.s1_form, text=label, width=10).grid(row=r, column=0, sticky="w")
            if label == "Address":
                self.addr_box = ttk.Combobox(self.s1_form, textvariable=var, values=[], width=32)
                self.addr_box.grid(row=r, column=1, sticky="we")
                self.find_btn = ttk.Button(self.s1_form, text="Find on my network", command=self.on_find)
                self.find_btn.grid(row=r, column=2, padx=6)
            else:
                ttk.Entry(self.s1_form, textvariable=var, show="*" if secret else "", width=34).grid(row=r, column=1, sticky="we")
        ttk.Label(self.s1_form, text="Just the IP is fine, e.g. 192.168.0.X (port 8095 is added for you)",
                  foreground="#555555").grid(row=3, column=1, sticky="w")
        self.connect_btn = ttk.Button(self.s1_form, text="Connect", command=self.on_connect)
        self.connect_btn.grid(row=4, column=1, sticky="w", pady=4)
        self.s1_state = ttk.Label(self.s1_form, text="", wraplength=420, foreground="#b00020")
        self.s1_state.grid(row=5, column=1, sticky="w")
        self.s1_done = ttk.Frame(self.s1)
        self.s1_done_label = ttk.Label(self.s1_done, text="")
        self.s1_done_label.pack(side="left")
        ttk.Button(self.s1_done, text="Change", command=self.on_change_server).pack(side="left", padx=8)

        # ---- step 2 ----
        self.s2 = self._section("Step 2 of 3:  Link the Chrome profile that is signed in to YouTube Music")
        ttk.Label(self.s2, wraplength=580, justify="left",
                  text="A small helper extension, added once, lets this app use the YouTube session Chrome already "
                       "has. No second sign-in.").pack(anchor="w", **pad)
        prow = ttk.Frame(self.s2)
        prow.pack(anchor="w", **pad)
        ttk.Label(prow, text="Chrome profile:").pack(side="left")
        self.profiles = browser.chrome_profiles()
        self.profile_var = tk.StringVar()
        labels = [label for _, label in self.profiles] or ["(Chrome profiles not found)"]
        self.profile_box = ttk.Combobox(prow, textvariable=self.profile_var, values=labels, state="readonly", width=36)
        saved = self.wf.store.get("chrome_profile", "")
        pick = next((i for i, (d, _) in enumerate(self.profiles) if d == saved), 0)
        self.profile_box.current(pick)
        self.profile_box.pack(side="left", padx=6)
        self.profile_box.bind("<<ComboboxSelected>>", lambda _e: self.on_profile_change())

        self.setup_btn = ttk.Button(self.s2, text="Open Chrome", command=self.on_setup_chrome)
        self.setup_btn.pack(anchor="w", padx=12, pady=(8, 2))
        ttk.Label(self.s2, text="Then, in that Chrome window:").pack(anchor="w", padx=12, pady=(2, 0))
        ttk.Label(self.s2, wraplength=560, justify="left",
                  text="1.  If the Extensions page doesn't load in Chrome, navigate to this address "
                       "(click the address bar, paste, press Enter):").pack(anchor="w", padx=28, pady=(2, 0))
        urow = ttk.Frame(self.s2)
        urow.pack(anchor="w", padx=44, pady=2)
        self.url_var = tk.StringVar(value="chrome://extensions")
        ttk.Entry(urow, textvariable=self.url_var, state="readonly", width=26).pack(side="left")
        ttk.Button(urow, text="Copy", command=self.on_copy_url).pack(side="left", padx=6)
        ttk.Label(self.s2, wraplength=560, justify="left",
                  text="2.  Turn on the  Developer mode  switch at the top right of that page.").pack(anchor="w", padx=28, pady=(4, 0))
        ttk.Label(self.s2, wraplength=560, justify="left",
                  text="3.  Click  Load unpacked,  press  Ctrl+V  in the folder box and click  Select Folder.  "
                       "(The app already copied the folder. If you copied something else since, use the button.)"
                  ).pack(anchor="w", padx=28, pady=(4, 0))
        ttk.Button(self.s2, text="Copy folder again", command=self.on_copy_folder).pack(anchor="w", padx=44, pady=(2, 6))
        self.folder_var = tk.StringVar()  # shown in the log, not as a step
        self.s2_state = ttk.Label(self.s2, wraplength=580,
                                  text=f"{WAIT} Waiting for the extension to report a YouTube session...")
        self.s2_state.pack(anchor="w", **pad)
        self.signin_btn = ttk.Button(self.s2, text="No extension? Use a separate sign-in window instead",
                                     command=self.on_open)
        self.signin_btn.pack(anchor="w", **pad)

        # ---- step 3 ----
        self.s3 = self._section("Step 3 of 3:  Send it to Music Assistant")
        self.label_var = tk.StringVar()
        self.label_row = ttk.Frame(self.s3)
        ttk.Label(self.label_row, text="Account name").pack(side="left")
        ttk.Entry(self.label_row, textvariable=self.label_var, width=28).pack(side="left", padx=6)
        self.label_row.pack(anchor="w", **pad)
        ttk.Label(self.s3, text="Filled in from Music Assistant when YouTube Music is already set up here. "
                                "You can change it; leave it empty if you are unsure.",
                  foreground="#555555", wraplength=580).pack(anchor="w", padx=12)
        row = ttk.Frame(self.s3)
        row.pack(anchor="w", **pad)
        self.send_btn = ttk.Button(row, text="Send to Music Assistant", command=self.on_send)
        self.send_btn.pack(side="left")
        ttk.Button(row, text="Check status", command=self.on_status).pack(side="left", padx=8)
        self.auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.s3, text="Keep Music Assistant updated automatically while this app is running",
                        variable=self.auto_var, command=self.on_auto_toggle).pack(anchor="w", **pad)
        self.tray_var = tk.BooleanVar(value=self.wf.store.get("tray", "") == "1")
        ttk.Checkbutton(self.s3, text="Keep running in the system tray when I close this window (so updates continue)",
                        variable=self.tray_var, command=self.on_tray_toggle).pack(anchor="w", padx=12, pady=2)
        self.s3_state = ttk.Label(self.s3, text="", wraplength=580)
        self.s3_state.pack(anchor="w", **pad)
        # How recently Chrome reported in; turns red when it goes quiet or Chrome is signed out.
        self.link_state = ttk.Label(self.s3, text="", wraplength=580)
        self.link_state.pack(anchor="w", **pad)
        self._link_level = "waiting"

        self._results: queue.Queue = queue.Queue()
        self._shown_auto = None
        self.wf.start_receiver()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        try:
            self.folder_var.set(f"Extension files: {self.wf.extension_folder()}")
        except OSError as err:
            self.folder_var.set(f"Extension files: could not be prepared ({err})")
        self.log("Ready. Steps 1 and 2 only need doing once.")
        if not self.wf.server:
            self.after(300, self.on_find)  # first run: look for Music Assistant by itself
        self.log(self.folder_var.get(), 2)
        self._step2_done = False
        self.after(100, self._drain)
        self.after(1000, self.refresh_link)
        self.refresh_step1()
        self.after(1500, self.poll_signin)

    # ---- helpers -------------------------------------------------------------------------
    def _section(self, title: str) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(self, text=title)
        frame.pack(fill="x", padx=12, pady=6)
        return frame

    def log(self, text: str, step: int | None = None) -> None:
        tag = f"STEP {step}" if step else "APP   "
        self.log_text.config(state="normal")
        self.log_text.insert("end", f"{time.strftime('%H:%M:%S')}  {tag}  {text}\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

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
        try:
            while True:
                step, text = self.wf.events.get_nowait()
                self.log(text, step)
        except queue.Empty:
            pass
        self.after(100, self._drain)

    def show(self, label: ttk.Label, result, step: int | None = None) -> None:
        if isinstance(result, Exception):
            label.config(text=f"Error: {result}")
            self.log(f"Error: {result}", step)
            return
        label.config(text=f"{OK if result.ok else '!'} {result.message}")
        self.log(result.message, step)

    # ---- step 1 --------------------------------------------------------------------------
    @staticmethod
    def _enable(frame, enabled: bool) -> None:
        for child in frame.winfo_children():
            try:
                child.state(["!disabled"] if enabled else ["disabled"])
            except (AttributeError, tk.TclError):
                pass
            App._enable(child, enabled)

    def refresh_gating(self) -> None:
        connected = self.wf.is_connected()
        self._enable(self.s2, connected)
        self._enable(self.s3, connected and self._step2_done)

    def refresh_step1(self) -> None:
        self.refresh_gating()
        if self.wf.is_connected():
            if hasattr(self, "label_row"):
                self.autofill_account()
            self.s1_form.pack_forget()
            self.s1_done_label.config(text=f"{OK} Connected to {self.wf.server}")
            self.s1_done.pack(anchor="w", padx=12, pady=6)
        else:
            self.s1_done.pack_forget()
            self.s1_form.pack(fill="x", padx=12, pady=4)

    def on_connect(self) -> None:
        self.connect_btn.config(state="disabled")
        self.s1_state.config(text="", foreground="#b00020")
        self.log("Signing in to Music Assistant...", 1)
        url, user, pw = self.server_var.get(), self.user_var.get().strip(), self.pass_var.get()
        self.run_bg(lambda: self.wf.connect(url, user, pw), self.after_connect)

    def after_connect(self, result) -> None:
        self.connect_btn.config(state="normal")
        self.pass_var.set("")  # never keep the password around
        if not isinstance(result, Exception) and result.ok:
            self.wf.store.set("username", self.user_var.get().strip())
            self.log(result.message, 1)
            self.refresh_step1()
        else:
            msg = str(result) if isinstance(result, Exception) else result.message
            self.s1_state.config(text=msg)
            self.log(f"Could not connect: {msg}", 1)

    def on_find(self) -> None:
        self.find_btn.config(state="disabled")
        self.s1_state.config(text="Looking for Music Assistant on your network...", foreground="#555555")
        self.log("Looking for Music Assistant on your network...", 1)
        self.run_bg(discovery.discover, self.after_find)

    def after_find(self, result) -> None:
        self.find_btn.config(state="normal")
        if isinstance(result, Exception) or not result:
            self.s1_state.config(text="Did not find one automatically. Type its address above.", foreground="#b00020")
            self.log("No Music Assistant found automatically." if not isinstance(result, Exception)
                     else f"Discovery failed: {result}", 1)
            return
        self.addr_box.config(values=[s.url for s in result])
        if not self.server_var.get().strip():
            self.server_var.set(result[0].url)
        names = "; ".join(f"{s.name} at {s.url}" for s in result)
        self.s1_state.config(text=f"Found: {names}" if len(result) > 1 else f"Found {result[0].label}",
                             foreground="#1b5e20")
        self.log(f"Found Music Assistant: {names}", 1)

    def on_change_server(self) -> None:
        self.wf.disconnect()
        self.refresh_step1()

    # ---- step 2 --------------------------------------------------------------------------
    def selected_profile(self) -> str | None:
        i = self.profile_box.current()
        return self.profiles[i][0] if 0 <= i < len(self.profiles) else None

    def on_profile_change(self) -> None:
        self.wf.store.set("chrome_profile", self.selected_profile() or "")

    def on_setup_chrome(self) -> None:
        """Copy the extension folder to the clipboard and open Chrome in the chosen profile."""
        folder = self.folder_var.get().replace("Extension files: ", "")
        self.clipboard_clear()
        self.clipboard_append(folder)
        profile = self.selected_profile()
        if browser.open_extensions_page(profile):
            self.log("Opened Chrome. If the Extensions page did not load, go to chrome://extensions, turn on "
                     "Developer mode (top right), click Load unpacked, press Ctrl+V and click Select Folder. "
                     "If Chrome shows its profile picker, choose the same profile there.", 2)
        else:
            self.log("Chrome was not found. Open Chrome yourself and follow the same steps.", 2)

    def on_copy_url(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.url_var.get())
        self.log("Copied chrome://extensions. Use 'Copy folder again' before the Load unpacked step.", 2)

    def on_copy_folder(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.folder_var.get().replace("Extension files: ", ""))
        self.log("Copied the extension folder. Paste it with Ctrl+V in the Load unpacked dialog.", 2)

    def on_open(self) -> None:
        self.run_bg(self.wf.open_signin_window, lambda r: self.show(self.s2_state, r, 2))

    def refresh_link(self) -> None:
        """Show how recently Chrome reported in, and say so loudly when it stops (every 30 s)."""
        status = self.wf.watchdog.status()
        self.link_state.config(text=f"{'!' if status.needs_attention else OK} {status.message}",
                               foreground="#b00020" if status.needs_attention else "")
        if status.level != self._link_level:
            if status.needs_attention:
                self.log(status.message, 2)
                if self._tray is not None:
                    self._tray.notify(status.message)
            elif self._link_level in ("quiet", "signed_out") and status.level == "ok":
                self.log("Chrome is reporting in again.", 2)
            self._link_level = status.level
        self.after(30000, self.refresh_link)

    def poll_signin(self) -> None:
        def done(signed_in):
            if signed_in is True and not self._step2_done:
                self._step2_done = True
                self.s2_state.config(text=f"{OK} Chrome is linked and signed in to YouTube. Step 2 done.")
                self.log("Chrome is linked and signed in to YouTube. Step 2 done.", 2)
                self.refresh_gating()
            auto = self.wf.last_auto
            if auto is not None and auto is not self._shown_auto:
                self._shown_auto = auto
                self.s3_state.config(text=f"{OK if auto.ok else '!'} {auto.message}")
            self.after(3000, self.poll_signin)
        self.run_bg(self.wf.signin_state, done)

    # ---- step 3 --------------------------------------------------------------------------
    def on_send(self) -> None:
        self.send_btn.config(state="disabled")
        self.s3_state.config(text=f"{WAIT} Sending...")
        self.log("Sending your YouTube session to Music Assistant...", 3)
        label = self.label_var.get().strip() or None
        self.run_bg(lambda: self.wf.send(label), self.after_send)

    def after_send(self, result) -> None:
        self.send_btn.config(state="normal")
        self.show(self.s3_state, result, 3)

    def on_tray_toggle(self) -> None:
        self.wf.store.set("tray", "1" if self.tray_var.get() else "0")
        self.log("The app will " + ("keep running in the system tray when closed." if self.tray_var.get()
                                    else "quit when this window is closed."), 3)

    def autofill_account(self) -> None:
        """Fill in the account name from Music Assistant if the box is empty. Never overwrite what you typed."""
        def done(name):
            if isinstance(name, str) and name and not self.label_var.get().strip():
                self.label_var.set(name)
                self.log(f"Filled in the account name from Music Assistant: {name}", 3)
        self.run_bg(self.wf.existing_account_name, done)

    def on_auto_toggle(self) -> None:
        self.wf.auto_send = self.auto_var.get()
        self.log("Automatic updates " + ("on." if self.wf.auto_send else "off."), 3)

    def on_status(self) -> None:
        self.s3_state.config(text=f"{WAIT} Checking...")
        self.run_bg(self.wf.check_status, lambda r: self.show(self.s3_state, r, 3))

    def on_close(self) -> None:
        """Closing the window hides it to the tray while automatic updates are on, otherwise quits."""
        if (self.tray_var.get() and self.wf.auto_send and self.wf.is_connected() and self._step2_done
                and self._tray is None):
            tray = self._tray_factory(lambda: self._results.put((lambda _: self.show_window(), None)),
                                      lambda: self._results.put((lambda _: self.quit_app(), None)))
            if tray.start():
                self._tray = tray
                self.withdraw()
                tray.notify("Still running in the tray, keeping YouTube Music logged in. Right-click to quit.")
                return
        self.quit_app()

    def show_window(self) -> None:
        if self._tray is not None:
            self._tray.stop()
            self._tray = None
        self.deiconify()
        self.lift()

    def quit_app(self) -> None:
        if self._tray is not None:
            self._tray.stop()
            self._tray = None
        self.wf.receiver.stop()
        self.destroy()


def main() -> None:
    App().mainloop()
