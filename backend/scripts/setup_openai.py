"""Interactive setup. Never accept keys as arguments or print secret values."""

from tkinter import StringVar, Tk, messagebox, ttk

from forge.credentials import TARGET, read_key, save_key


def main(risk=False):
    target = "ForgeHacks2026/OpenAI/Risk" if risk else TARGET
    root = Tk()
    root.title("ForgeHacks | OpenAI setup")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    frame = ttk.Frame(root, padding=24)
    frame.grid()
    ttk.Label(
        frame,
        text="Risk Agent" if risk else "AI Monitoring Agent",
        font=("Segoe UI", 15, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        frame,
        text="Paste the Forge Hacks 2026 project API key below.\nIt will be saved in Windows Credential Manager for this Windows user.",
    ).pack(anchor="w", pady=10)
    field = ttk.Entry(frame, width=55, show="*", exportselection=False)
    field.pack(fill="x")
    status = StringVar(
        value="Local storage only. No model request will be sent."
        if risk
        else "One paid GPT-6.1 Terra request to OpenAI using a fictional notice.\nNo history or watchlist is sent."
    )
    ttk.Label(frame, textvariable=status, wraplength=440).pack(anchor="w", pady=12)

    def save():
        key = field.get().strip()
        try:
            prior = read_key(target)
            if (
                prior
                and prior != key
                and not messagebox.askyesno(
                    "Replace key?",
                    "Replace the previously saved ForgeHacks key?",
                    parent=root,
                )
            ):
                return
            save_key(key, target)
            if read_key(target) != key:
                raise OSError()
        except ValueError:
            status.set("Paste a complete OpenAI secret key beginning with sk-.")
            return
        except (OSError, UnicodeError):
            status.set("Could not access Windows Credential Manager. No API test ran.")
            return
        field.delete(0, "end")
        button.config(state="disabled")
        if risk:
            status.set(
                "Risk Agent key saved and read back successfully. You can close this window."
            )
            button.config(text="Close", state="normal", command=root.destroy)
            return
        status.set("Saved. Testing the Responses API once...")
        root.update_idletasks()
        from forge.terra import check_key

        result = check_key(key)
        print("ForgeHacks credential saved. API test:", result, flush=True)
        if result == "verified":
            status.set("Verified. The key is saved and the sample passed.")
            root.after(1800, root.destroy)
        else:
            status.set(
                "Key saved. API test returned "
                + result
                + ". Close this window and share only this status."
            )
            button.config(text="Close", state="normal", command=root.destroy)

    button = ttk.Button(
        frame,
        text="Save Risk Agent key" if risk else "Save and test once",
        command=save,
    )
    button.pack(anchor="e")
    field.focus_force()
    root.mainloop()


if __name__ == "__main__":
    import sys

    main(risk=sys.argv[1:] == ["--risk"])
