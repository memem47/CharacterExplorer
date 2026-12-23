import tkinter as tk
from tkinter import ttk
import bands
class Panel:
    def __init__(self,parent,s,definitions,height=3,minimum=0,endpoints=False):
        self.minimum=minimum;self.endpoints=endpoints;self.parent=parent;self.enabled=True
        self.mode=tk.StringVar()
        bar=ttk.Frame(parent);bar.pack(fill='x')
        ttk.Combobox(bar,textvariable=self.mode,values=('fixed','random'),state='readonly',width=9).pack(side='left')
        ttk.Button(bar,text='全選択',command=self.all).pack(side='left')
        ttk.Button(bar,text='全解除',command=lambda:self.box.selection_clear(0,'end')).pack(side='left')
        row=ttk.Frame(parent);row.pack(fill='both',expand=True)
        self.box=tk.Listbox(row,selectmode='multiple',exportselection=False,height=height)
        self.box.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(row,command=self.box.yview);scroll.pack(side='right',fill='y');self.box.configure(yscrollcommand=scroll.set)
        self.set(s,definitions)
    def all(self):
        self.mode.set('random');self.box.selection_set(0,'end')
    def set(self,s,definitions):
        self.mode.set(s['mode']);self.keys=list(bands.labels(definitions));self.box.delete(0,'end')
        selected=bands.chosen(s,definitions,self.minimum,self.endpoints)
        for i,(k,v) in enumerate(bands.labels(definitions).items()):
            self.box.insert('end',v)
            if k in selected:self.box.selection_set(i)
    def get(self):
        selected=[self.keys[i] for i in self.box.curselection()]
        if not selected or (self.mode.get()=='fixed' and len(selected)!=1):raise ValueError('fixedは1段階、randomは1段階以上選択')
        return {'mode':'fixed','value':selected[0]} if self.mode.get()=='fixed' else {'mode':'random','candidates':selected}

    def set_enabled(self,enabled):
        self.enabled=enabled
        def walk(parent):
            for child in parent.winfo_children():
                if isinstance(child,ttk.Combobox):child.configure(state='readonly' if enabled else 'disabled')
                elif isinstance(child,ttk.Button):child.state(['!disabled'] if enabled else ['disabled'])
                elif isinstance(child,tk.Listbox):child.configure(state='normal' if enabled else 'disabled')
                # Scrollbars remain usable for reading inactive choices. They do not expose -state.
                walk(child)
        walk(self.parent)
