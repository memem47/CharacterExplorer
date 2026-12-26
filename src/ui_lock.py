"""Application-level UI lock; generation workers remain active."""
import tkinter as tk
from tkinter import ttk,messagebox
import local_password

class Lock:
    def __init__(self,win):
        self.win=win;self.overlay=None;self.focus=None
    @property
    def locked(self):return self.overlay is not None
    def lock(self):
        if self.locked:return
        # Refuse while secondary windows are open to avoid hidden active controls.
        def windows(w):
            for child in w.winfo_children():
                if isinstance(child,tk.Toplevel) and child.winfo_exists():yield child
                yield from windows(child)
        if any(windows(self.win)):
            messagebox.showinfo('操作ロック','先に別ウィンドウを閉じてください',parent=self.win);return
        if not local_password.path().exists() and not local_password.authorize(self.win):return
        self.focus=self.win.focus_get()
        self.win.update_idletasks()
        saved=(self.win.geometry(),self.win.state(),self.win.minsize(),self.win.resizable(),self.win.title())
        frame=ttk.Frame(self.win,padding=8)
        self.overlay=frame
        frame.place(x=0,y=0,relwidth=1,relheight=1);frame.lift()
        center=ttk.Frame(frame);center.place(relx=.5,rely=.5,anchor='center')
        ttk.Label(center,text='操作ロック中').pack(pady=3)
        entry=ttk.Entry(center,show='*',width=30);entry.pack(pady=3)
        msg=tk.StringVar();ttk.Label(center,textvariable=msg).pack()
        def unlock(event=None):
            if not local_password.verify(entry.get()):
                entry.delete(0,'end');msg.set('パスワードが違います');entry.focus_set();return
            frame.grab_release();frame.destroy();self.overlay=None
            geometry,state,minimum,resizable,title=saved
            self.win.resizable(*resizable);self.win.minsize(*minimum);self.win.title(title)
            self.win.geometry(geometry);self.win.state(state)
            if self.focus and self.focus.winfo_exists():self.focus.focus_set()
        ttk.Button(center,text='ロック解除',command=unlock).pack(pady=3)
        entry.bind('<Return>',unlock)
        frame.grab_set();entry.focus_set()
        self.win.state('normal');self.win.minsize(240,120);self.win.resizable(False,False)
        self.win.title('Locked')
        self.win.geometry('280x145')
        frame.lift()
