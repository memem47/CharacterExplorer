"""Anatomy settings panel."""
import tkinter as tk
from tkinter import ttk
import copy
import anatomy
import band_gui

class Panel:
    def __init__(self,parent,c,lib):
        self.lib=lib
        self.enabled=tk.BooleanVar()
        ttk.Checkbutton(parent,text='部位別機械化・ロボット形態を使用（OFFは従来の機械度）',variable=self.enabled).grid(row=0,column=0,columnspan=5,sticky='w')
        ttk.Label(parent,text='異形構造は完全機械型として生成。浮遊型は脚なし、多脚型は4脚以上。',wraplength=800).grid(row=1,column=0,columnspan=5,sticky='w')
        self.rows={}
        for i,k in enumerate((*anatomy.OPTIONS,*anatomy.NUMBERS),2):
            ttk.Label(parent,text=anatomy.LABELS[k]).grid(row=i,column=0,sticky='w',pady=4)
            if k in anatomy.NUMBERS:
                frame=ttk.Frame(parent);frame.grid(row=i,column=1,columnspan=4,sticky='ew')
                self.rows[k]=band_gui.Panel(frame,c['anatomy'][k],lib['bands'],height=2,endpoints=True);continue
            mode=tk.StringVar();value=tk.StringVar();other=tk.StringVar()
            ttk.Combobox(parent,textvariable=mode,values=('fixed','random'),state='readonly',width=9).grid(row=i,column=1)
            ttk.Entry(parent,textvariable=value,width=28).grid(row=i,column=2)
            ttk.Entry(parent,textvariable=other,width=10).grid(row=i,column=3)
            hint=' / '.join(map(str,anatomy.OPTIONS[k])) if k in anatomy.OPTIONS else '固定値 または 最小 / 最大 (0〜100)'
            ttk.Label(parent,text=hint).grid(row=i,column=4,sticky='w')
            self.rows[k]=(mode,value,other)
        ttk.Label(parent,text='種類・本数のrandomは候補をカンマ区切り。部位機械度は段階名を選択。').grid(row=13,column=0,columnspan=5,sticky='w')
        self.set(c['anatomy'])
    def set(self,s,lib=None):
        if lib is not None:self.lib=lib
        self.enabled.set(s['enabled'])
        for k,row in self.rows.items():
            if k in anatomy.NUMBERS:row.set(s[k],self.lib['bands']);continue
            m,v,o=row
            a=s[k];m.set(a['mode']);o.set('')
            if a['mode']=='fixed':v.set(str(a['value']))
            elif k in anatomy.NUMBERS:v.set(str(a['min']));o.set(str(a['max']))
            else:v.set(','.join(map(str,a['candidates'])))
    def get(self):
        s={'enabled':self.enabled.get()}
        for k,row in self.rows.items():
            if k in anatomy.NUMBERS:s[k]=row.get();continue
            m,v,o=row
            mode=m.get()
            conv=int if k in anatomy.NUMBERS or k in ('arms','legs') else str
            if mode=='fixed':s[k]={'mode':mode,'value':conv(v.get().strip())}
            elif k in anatomy.NUMBERS:s[k]={'mode':mode,'min':int(v.get()),'max':int(o.get())}
            else:s[k]={'mode':mode,'candidates':[conv(x.strip()) for x in v.get().split(',')]}
        anatomy.domains({'anatomy':s},self.lib)
        return s
