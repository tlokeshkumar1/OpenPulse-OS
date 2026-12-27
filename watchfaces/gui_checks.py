"""Run explicitly with a real or virtual Tk display."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import engine as e
from .editor import Editor, tk


class GUI(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.ed = Editor(self.root)
        self.root.update()

    def test_pointer_drag(self):
        ed = self.ed
        for name, x, y in [
            ("<Button-1>", 120, 140),
            ("<B1-Motion>", 130, 155),
            ("<ButtonRelease-1>", 130, 155),
        ]:
            ed.canvas.event_generate(name, x=x, y=y)
            self.root.update()
        c = ed.layers[ed.i]
        self.assertEqual((c["kind"], c["x"], c["y"]), ("time", 130, 155))

    def test_edit(self):
        ed = self.ed
        ed.kind.set("analog")
        ed.add()
        ed.fields["size"].set(90)
        ed.apply()
        ed.move(-1)
        self.assertEqual(ed.layers[-2]["size"], 90)
        ed.fields["size"].set(-1)
        ed.apply()
        self.assertEqual(ed.layers[-2]["size"], 90)
        ed.remove()
        self.assertFalse(any(c["kind"] == "analog" for c in ed.layers))

    def test_files(self):
        ed = self.ed
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "output"
        with patch(
            "watchfaces.editor.filedialog.asksaveasfilename", return_value=str(path)
        ):
            ed.output("Inventory")
            inv = json.loads(path.read_text())
            for mode, key in [
                ("Little", "little.raw"),
                ("Big", "big.raw"),
                ("PNG", "preview.png"),
            ]:
                ed.output(mode)
                self.assertEqual(e.digest(path.read_bytes()), inv[key])
            ed.output("Project")
            self.assertEqual(e.load(path), ed.p)
