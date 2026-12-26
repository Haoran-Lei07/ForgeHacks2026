"""Interactive setup for the local SiteWatch account build."""
import tkinter as tk
from tkinter import ttk
from threading import Thread
from queue import SimpleQueue, Empty
import webbrowser

from account_setup import check, project_url, save, settings


def main():
    root = tk.Tk()
    root.title("SiteWatch V11 - Connect Supabase")
    root.resizable(False, False)
    container = ttk.Frame(root, padding=24)
    container.pack()
    label = lambda message: ttk.Label(container, text=message, wraplength=480)
    ttk.Label(container, text="Connect Supabase", font=("Segoe UI", 16, "bold")).pack(anchor="w")
    label("1. Paste the browser address from your Supabase project dashboard.").pack(anchor="w", pady=(16, 5))
    address = ttk.Entry(container, width=68)
    address.pack(fill="x")
    status = tk.StringVar()
    results = SimpleQueue()

    def open_keys():
        try:
            url = project_url(address.get())
        except SystemExit as error:
            status.set(str(error))
            return
        ref = url.split("//")[1].split(".")[0]
        webbrowser.open(f"https://supabase.com/dashboard/project/{ref}/settings/api-keys")

    ttk.Button(container, text="Open API Keys", command=open_keys).pack(anchor="w", pady=8)
    label("2. Paste the Publishable key (sb_publishable_...). Never enter a secret key or database password.").pack(anchor="w", pady=(12, 5))
    key = ttk.Entry(container, width=68, show="*")
    key.pack(fill="x")
    ttk.Label(container, textvariable=status, wraplength=470).pack(anchor="w", pady=12)

    def verify(config):
        try:
            check(config)
            save(config)
        except (OSError, SystemExit) as error:
            results.put(str(error))
        except Exception:
            results.put("Unable to verify project settings. Please retry.")
        else:
            results.put(None)

    def finish():
        try:
            error = results.get_nowait()
        except Empty:
            root.after(150, finish)
            return
        if error:
            status.set(error)
            button.configure(state="normal")
        else:
            status.set("Connected. Settings saved locally. You can close this window.")
            key.delete(0, "end")
            button.configure(text="Close", state="normal", command=root.destroy)

    def connect():
        try:
            config = settings(address.get(), key.get())
        except SystemExit as error:
            status.set(str(error))
            return
        button.configure(state="disabled")
        status.set("Verifying email login and signing keys...")
        Thread(target=verify, args=(config,), daemon=True).start()
        root.after(150, finish)

    button = ttk.Button(container, text="Verify and save", command=connect)
    button.pack(anchor="e")
    root.attributes("-topmost", True)
    root.after(1200, lambda: root.attributes("-topmost", False))
    address.focus_set()
    root.mainloop()


if __name__ == "__main__":
    main()
