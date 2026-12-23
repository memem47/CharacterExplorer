import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import tkinter as tk
from tkinter import ttk
import band_gui
class BandGuiStateTests(unittest.TestCase):
    def test_toggle(self):
        try:root=tk.Tk()
        except tk.TclError as exc:self.skipTest(str(exc))
        try:
            root.withdraw()
            panel=band_gui.Panel(ttk.Frame(root),{'mode':'fixed','value':'A'},[{'name':'A'}])
            panel.set_enabled(False)
            self.assertEqual(str(panel.box.cget('state')),'disabled')
            self.assertEqual(panel.get(),{'mode':'fixed','value':'A'})
            panel.set_enabled(True)
            self.assertEqual(str(panel.box.cget('state')),'normal')
        finally:root.destroy()
