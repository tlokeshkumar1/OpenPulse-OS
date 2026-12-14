import json
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import Image, ImageTk

from . import engine as e
from .designs import NAMES, design


class Editor:
    def __init__(self, root):
        self.root = root
        root.title("OpenPulse   /   Face Studio")
        self.dirty = False
        self.drag = None
        self.when = e.DEMO
        self.live = tk.BooleanVar()
        root.protocol("WM_DELETE_WINDOW", self.close)
        bar = ttk.Frame(root, padding=10)
        bar.pack(fill="x")
        self.preset = ttk.Combobox(bar, values=NAMES, state="readonly", width=11)
        self.preset.current(0)
        self.preset.pack(side="left", padx=4)
        for title, cmd in [
            ("New preset", self.new),
            ("Open", self.open),
            ("Save as", lambda: self.output("Project")),
            ("Background", self.image),
        ]:
            ttk.Button(bar, text=title, command=cmd).pack(side="left", padx=2)
        self.mode = ttk.Combobox(
            bar,
            values=("PNG", "Little", "Big", "Inventory"),
            state="readonly",
            width=10,
        )
        self.mode.current(0)
        self.mode.pack(side="left", padx=5)
        ttk.Button(
            bar, text="Export", command=lambda: self.output(self.mode.get())
        ).pack(side="left")
        body = ttk.Frame(root, padding=12)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body, padding=6)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="LAYERS   /   TOP FIRST").pack(anchor="w", pady=6)
        self.list = tk.Listbox(left, width=21, height=15, exportselection=False)
        self.list.pack(fill="both", expand=True)
        self.list.bind("<<ListboxSelect>>", self.choose)
        self.kind = ttk.Combobox(left, values=e.KINDS, state="readonly", width=15)
        self.kind.current(0)
        self.kind.pack(pady=5, fill="x")
        buttons = ttk.Frame(left)
        buttons.pack()
        for i, (name, cmd) in enumerate(
            [
                ("Add", self.add),
                ("Remove", self.remove),
                ("Raise", lambda: self.move(1)),
                ("Lower", lambda: self.move(-1)),
            ]
        ):
            ttk.Button(buttons, text=name, command=cmd, width=8).grid(
                row=i // 2, column=i % 2, pady=2
            )
        mid = tk.Frame(body, bg="#151C29", padx=22, pady=16)
        mid.pack(side="left", padx=8, fill="y")
        self.title = tk.Label(mid, bg="#151C29", fg="#65EAFA")
        self.title.pack(pady=(0, 14))
        self.canvas = tk.Canvas(mid, width=240, height=284, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.motion)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        tk.Label(
            mid, text="240 × 284    /    SYNTHETIC", fg="#ADB9C9", bg="#151C29"
        ).pack(pady=8)
        ttk.Checkbutton(
            mid, text="Local clock", variable=self.live, command=self.refresh_time
        ).pack()
        right = ttk.Frame(body, padding=6)
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="COMPONENT").pack(anchor="w", pady=6)
        self.fields = {}
        for key, label in [
            ("x", "Centre X"),
            ("y", "Centre Y"),
            ("size", "Size (px)"),
            ("font", "Font"),
            ("color", "Colour"),
            ("label", "Label text"),
        ]:
            ttk.Label(right, text=label).pack(anchor="w")
            v = self.fields[key] = tk.StringVar()
            field = (
                ttk.Combobox(right, state="readonly", textvariable=v, values=e.FONTS)
                if key == "font"
                else ttk.Entry(right, textvariable=v)
            )
            field.pack(fill="x", pady=(0, 5))
        ttk.Button(right, text="Pick colour", command=self.color).pack(fill="x")
        ttk.Button(right, text="Apply changes", command=self.apply).pack(
            fill="x", pady=7
        )
        self.status = tk.StringVar(
            value="Drag a layer or edit its centre. Apply fields before saving."
        )
        ttk.Label(root, textvariable=self.status, padding=10).pack(anchor="w")
        self.install(design(NAMES[0]))
        root.after(1000, self.tick)

    def confirm(self):
        return not self.dirty or messagebox.askyesno(
            "Unsaved changes", "Discard unsaved changes?"
        )

    def close(self):
        if self.confirm():
            self.root.destroy()

    def new(self):
        if self.confirm():
            self.install(design(self.preset.get()))

    def install(self, p):
        self.p = p
        self.live.set(False)
        self.when = e.DEMO
        self.dirty = False
        self.drag = None
        self.title.config(text=p["name"])
        self.select(len(p["layers"]) - 1)

    @property
    def layers(self):
        return self.p["layers"]

    def choose(self, event):
        selected = self.list.curselection()
        if selected:
            self.select(len(self.layers) - 1 - selected[0])

    def select(self, i):
        self.i = i
        self.list.delete(0, "end")
        for c in reversed(self.layers):
            self.list.insert("end", c["label"] if c["kind"] == "label" else c["kind"])
        index = len(self.layers) - 1 - i
        self.list.selection_set(index)
        self.list.see(index)
        for k, v in self.fields.items():
            v.set(self.layers[i][k])
        self.draw()

    def draw(self):
        self.photo = ImageTk.PhotoImage(e.render(self.p, self.when))
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.canvas.create_rectangle(
            *e.bounds(self.layers[self.i], self.when), outline="#37CFFF", dash=(3, 3)
        )

    def refresh_time(self):
        when = datetime.now() if self.live.get() else e.DEMO
        try:
            e.validate(self.p, when)
        except ValueError as exc:
            self.live.set(False)
            self.status.set(str(exc) + " at local time. Using demo clock.")
            when = e.DEMO
        self.when = when
        self.draw()

    def tick(self):
        if self.live.get():
            self.refresh_time()
        self.root.after(1000, self.tick)

    def commit(self, layers, i):
        p = dict(self.p, layers=layers)
        try:
            e.validate(p)
            e.validate(p, self.when)
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.p = p
        self.dirty = True
        self.select(i)
        self.status.set("Edited. Save as an OpenPulse project to keep changes.")

    def press(self, event):
        self.drag = None
        for i in reversed(range(len(self.layers))):
            c = self.layers[i]
            l, t, r, b = e.bounds(c, self.when)
            if l <= event.x < r and t <= event.y < b:
                self.select(i)
                self.drag = (event.x - c["x"], event.y - c["y"])
                break

    def motion(self, event):
        if self.drag:
            c = self.layers[self.i].copy()
            e.clamp(c, event.x - self.drag[0], event.y - self.drag[1], self.when)
            self.replace(c)

    def release(self, event):
        self.drag = None

    def replace(self, c):
        layers = self.layers.copy()
        layers[self.i] = c
        self.commit(layers, self.i)

    def add(self):
        k = self.kind.get()
        c = e.layer(
            k,
            120,
            142,
            150 if k == "analog" else 20,
            label="Text" if k == "label" else "",
        )
        self.commit(self.layers + [c], len(self.layers))

    def remove(self):
        self.commit(
            self.layers[: self.i] + self.layers[self.i + 1 :], max(0, self.i - 1)
        )

    def move(self, delta):
        layers = self.layers.copy()
        j = self.i + delta
        if 0 <= j < len(layers):
            layers.insert(j, layers.pop(self.i))
            self.commit(layers, j)

    def color(self):
        value = colorchooser.askcolor(self.layers[self.i]["color"])[1]
        if value:
            self.fields["color"].set(value)

    def apply(self):
        c = self.layers[self.i].copy()
        try:
            for k, v in self.fields.items():
                c[k] = int(v.get()) if k in ("x", "y", "size") else v.get()
        except ValueError:
            self.status.set("Enter whole numbers for position and size.")
            return
        self.replace(c)

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("Project", "*.json")])
        if path and self.confirm():
            try:
                self.install(e.load(path))
                self.status.set("Project opened")
            except (
                OSError,
                ValueError,
                SyntaxError,
                Image.DecompressionBombError,
            ) as exc:
                messagebox.showerror("Cannot open", str(exc))

    def image(self):
        path = filedialog.askopenfilename(filetypes=[("Image", "*.jpg *.jpeg *.png")])
        if path:
            try:
                self.p["background"] = e.import_background(path)
                self.dirty = True
                self.draw()
            except (
                OSError,
                ValueError,
                SyntaxError,
                Image.DecompressionBombError,
            ) as exc:
                messagebox.showerror("Cannot import", str(exc))

    def output(self, mode):
        ext = {
            "Project": ".json",
            "PNG": ".png",
            "Inventory": ".inventory.json",
            "Little": ".le.raw",
            "Big": ".be.raw",
        }[mode]
        path = filedialog.asksaveasfilename(
            defaultextension=ext, initialfile="face" + ext
        )
        if not path:
            return
        try:
            if mode == "Project":
                e.save(self.p, path)
                self.dirty = False
            elif mode == "Inventory":
                Path(path).write_text(
                    json.dumps(e.inventory(self.p, self.when), indent=2),
                    encoding="utf8",
                )
            else:
                im = e.render(self.p, self.when)
                Path(path).write_bytes(
                    e.png(im) if mode == "PNG" else e.rgb565(im, mode.lower())
                )
            self.status.set("Saved " + Path(path).name)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Cannot save", str(exc))


def main():
    root = tk.Tk()
    Editor(root)
    root.mainloop()
