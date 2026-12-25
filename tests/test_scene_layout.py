"""GUI regression test; requires a Tk display."""
import sys,unittest
from pathlib import Path
import tkinter as tk
from tkinter import ttk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from scene_explorer_gui import main_layout

class LayoutTests(unittest.TestCase):
    def test_footer_stays_visible_with_large_tabs_and_status(self):
        try:win=tk.Tk()
        except tk.TclError as exc:self.skipTest(str(exc))
        try:
            status=tk.StringVar(master=win,value='ready')
            book,bar=main_layout(win,status)
            buttons=[]
            for i in range(7):
                b=ttk.Button(bar,text='Button '+str(i))
                b.grid(row=i//4,column=i%4,sticky='ew',padx=2,pady=2)
                buttons.append(b)
            for height in (300,2400):
                tab=ttk.Frame(book,width=1600,height=height)
                tab.pack_propagate(False)
                ttk.Label(tab,text='large content').pack()
                book.add(tab,text=str(height))
            win.geometry('800x600');win.update()
            for tab in book.tabs():
                book.select(tab)
                status.set('long status '*1000)
                win.update()
                for b in buttons:
                    self.assertTrue(b.winfo_ismapped())
                    self.assertGreater(b.winfo_height(),1)
                    self.assertLessEqual(b.winfo_rooty()+b.winfo_height(),win.winfo_rooty()+win.winfo_height())
                    self.assertLessEqual(b.winfo_rootx()+b.winfo_width(),win.winfo_rootx()+win.winfo_width())
        finally:win.destroy()
