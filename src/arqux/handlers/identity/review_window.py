"""Optional desktop approval for local MCP servers. Never reads a tool answer."""

from __future__ import annotations

import asyncio
import sys


async def desktop_review(message: str) -> str:
    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            "-m",
            "arqux.handlers.identity.review_window",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        return "unavailable"
    try:
        result = await asyncio.wait_for(process.communicate(message.encode("utf-8")), timeout=180)
        if process.returncode == 25 and result and result[0]:
            return "correction:" + result[0].decode("utf-8", "replace")[:320]
        if process.returncode == 23:
            return "approved"
        return "declined" if process.returncode == 24 else "unavailable"
    except (TimeoutError, asyncio.TimeoutError, OSError):
        return "unavailable"
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


def show(message: str) -> int:
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("ArqUX · Revisar aprendizaje personal")
    root.minsize(480, 360)
    root.geometry("730x530")
    accepted = False
    check = tk.BooleanVar(value=False)
    suggestion = tk.StringVar()
    revised = False

    def correct():
        nonlocal revised
        if suggestion.get().strip():
            revised = True
            root.destroy()

    def update(*_):
        editing = bool(suggestion.get().strip())
        accept.configure(state="normal" if check.get() and not editing else "disabled")
        revise.configure(state="normal" if editing else "disabled")

    def approve():
        nonlocal accepted
        if check.get() and not suggestion.get().strip():
            accepted = True
            root.destroy()

    footer = ttk.Frame(root, padding=14)
    footer.pack(side="bottom", fill="x")
    buttons = ttk.Frame(footer)
    buttons.pack(side="bottom", fill="x", pady=6)
    accept = ttk.Button(buttons, text="Guardar esta revisión", state="disabled", command=approve)
    accept.pack(side="right")
    ttk.Button(buttons, text="Descartar", command=root.destroy).pack(side="left")
    revise = ttk.Button(buttons, text="Devolver para corregir", state="disabled", command=correct)
    revise.pack(side="left", padx=6)
    ttk.Label(
        footer, text="Corrección opcional. Se devuelve al diálogo sin guardar el cambio."
    ).pack(anchor="w")
    ttk.Entry(
        footer,
        textvariable=suggestion,
        validate="key",
        validatecommand=(root.register(lambda v: len(v) <= 320), "%P"),
    ).pack(fill="x", pady=4)
    suggestion.trace_add("write", update)
    ttk.Checkbutton(
        footer,
        text="He leído la propuesta y autorizo este cambio exacto.",
        variable=check,
        command=update,
    ).pack(anchor="w")
    area = ttk.Frame(root, padding=14)
    area.pack(fill="both", expand=True)
    view = tk.Text(area, wrap="word", padx=12, pady=12, font="TkTextFont")
    scroll = ttk.Scrollbar(area, command=view.yview)
    scroll.pack(side="right", fill="y")
    view.configure(yscrollcommand=scroll.set)
    view.pack(fill="both", expand=True)
    view.insert("1.0", message)
    view.configure(state="disabled")
    root.bind("<Escape>", lambda e: root.destroy())
    root.after(175000, root.destroy)
    root.mainloop()
    if revised:
        sys.stdout.buffer.write(suggestion.get().strip().encode("utf8"))
        return 25
    return 23 if accepted else 24


if __name__ == "__main__":
    raise SystemExit(show(sys.stdin.buffer.read().decode("utf-8")))
