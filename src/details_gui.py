"""Scrollable finishing detail controls; edits are collected with other GUI settings."""
import tkinter as tk
from tkinter import ttk
import details
class Panel:
    def __init__(self,parent,c,lib):
        self.parent=parent;self.set(c,lib)
    def set(self,c,lib):
        for child in self.parent.winfo_children():child.destroy()
        self.lib=lib;s=c.get(details.KEY,details.defaults())
        top=ttk.Frame(self.parent);top.pack(fill='x')
        self.mode=tk.StringVar(value=s['mode']);self.limit=tk.StringVar(value=str(s['max_count']))
        ttk.Label(top,text='方式').pack(side='left')
        ttk.Combobox(top,textvariable=self.mode,values=('none','fixed','random'),state='readonly',width=10).pack(side='left')
        ttk.Label(top,text='ランダム最大数 (0〜20)').pack(side='left',padx=8)
        ttk.Spinbox(top,from_=0,to=20,textvariable=self.limit,width=5).pack(side='left')
        ttk.Label(self.parent,text='none: 無効 / fixed: 選択すべて / random: 0〜最大数を重複なしで抽選。適用できない部位は除外。').pack(anchor='w')
        canvas=tk.Canvas(self.parent,highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(self.parent,command=canvas.yview);scroll.pack(side='right',fill='y');canvas.configure(yscrollcommand=scroll.set)
        body=ttk.Frame(canvas);wid=canvas.create_window((0,0),window=body,anchor='nw')
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width));body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        self.rows={}
        for i,(k,label) in enumerate(details.LABELS.items()):
            body.columnconfigure(i%2,weight=1)
            frame=ttk.LabelFrame(body,text=label,padding=4);frame.grid(row=i//2,column=i%2,sticky='nsew',padx=3,pady=3)
            names=list(lib.get(k,{}));box=tk.Listbox(frame,selectmode='multiple',exportselection=False,height=5)
            box.pack(side='top',fill='both',expand=True)
            for j,n in enumerate(names):
                box.insert('end',n+' | '+', '.join(lib[k][n].get('positive_add',[])))
                if n in s.get('selected',{}).get(k,[]):box.selection_set(j)
            row=ttk.Frame(frame);row.pack(fill='x')
            ttk.Button(row,text='全選択',command=lambda b=box:(self.mode.set('random'),b.selection_set(0,'end'))).pack(side='left')
            ttk.Button(row,text='全解除',command=lambda b=box:b.selection_clear(0,'end')).pack(side='left')
            self.rows[k]=(box,names)
    def get(self):
        s={'mode':self.mode.get(),'max_count':int(self.limit.get()),'selected':{k:[names[i] for i in box.curselection()] for k,(box,names) in self.rows.items()}}
        details.candidates({details.KEY:s},self.lib)
        return s
