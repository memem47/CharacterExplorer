"""Asset profiles; independent of character genetics."""
import copy
import tkinter as tk
from tkinter import ttk
import assets
import band_gui

class Panel:
    def __init__(self,parent,c,lib):
        self.lib=lib;self.kind=tk.StringVar();self.style=tk.StringVar();self.rows={};self.profiles={};self.frames={}
        ttk.Label(parent,text='生成対象').grid(row=0,column=0,sticky='w')
        ttk.Combobox(parent,textvariable=self.kind,values=assets.TYPES,state='readonly').grid(row=0,column=1,sticky='ew')
        ttk.Label(parent,text='画風').grid(row=1,column=0,sticky='w')
        ttk.Combobox(parent,textvariable=self.style,values=assets.STYLES,state='readonly').grid(row=1,column=1,sticky='ew')
        ttk.Label(parent,text='装備ごとの設定（種類・色・材質は候補をカンマ区切り、品質は段階選択）',wraplength=900).grid(row=2,column=0,columnspan=5,sticky='w')
        for i,kind in enumerate(assets.TYPES[1:]):
            frame=ttk.LabelFrame(parent,text=assets.LABELS[kind],padding=4);frame.grid(row=3+i//2,column=(i%2)*3,columnspan=3,sticky='nsew',padx=3,pady=3)
            self.frames[kind]=frame
            for row,key in enumerate(('shape','color','material','quality')):
                if key=='quality':
                    panel=ttk.LabelFrame(frame,text='装備品質');panel.grid(row=row,column=0,columnspan=4,sticky='ew')
                    self.rows[kind,key]=band_gui.Panel(panel,c['asset_profiles'][kind][key],lib['gearquality']);continue
                m=tk.StringVar();v=tk.StringVar();o=tk.StringVar();self.rows[kind,key]=(m,v,o)
                ttk.Label(frame,text=key).grid(row=row,column=0)
                ttk.Combobox(frame,textvariable=m,values=('fixed','random'),state='readonly',width=8).grid(row=row,column=1)
                ttk.Entry(frame,textvariable=v,width=28).grid(row=row,column=2)
                if key=='quality':ttk.Entry(frame,textvariable=o,width=6).grid(row=row,column=3)
            ttk.Label(frame,text='形状: '+', '.join(lib['assets']['shapes'][kind]),wraplength=420).grid(row=4,column=0,columnspan=4,sticky='w')
        ttk.Label(parent,text='色: '+', '.join(lib['assets']['colors'])+' / 材質: '+', '.join(lib['assets']['materials']),wraplength=950).grid(row=5,column=0,columnspan=6,sticky='w')
        self.set(c)
        self.kind.trace_add('write',self.refresh)
        self.refresh()
    def refresh(self,*args):
        for kind,frame in self.frames.items():
            if kind==self.kind.get():frame.grid()
            else:frame.grid_remove()
    def set(self,c,lib=None):
        if lib is not None:self.lib=lib
        self.kind.set(c['asset_type']);self.style.set(c['art_style'])
        for (kind,key),row in self.rows.items():
            if key=='quality':row.set(c['asset_profiles'][kind][key],self.lib['gearquality']);continue
            m,v,o=row
            s=c['asset_profiles'][kind][key];m.set(s['mode']);o.set('')
            if s['mode']=='fixed':v.set(str(s['value']))
            elif key=='quality':v.set(str(s['min']));o.set(str(s['max']))
            else:v.set(','.join(s['candidates']))
    def get(self,c):
        c['asset_type']=self.kind.get();c['art_style']=self.style.get()
        for (kind,key),row in self.rows.items():
            if key=='quality':c['asset_profiles'][kind][key]=row.get();continue
            m,v,o=row
            mode=m.get()
            if key=='quality':s={'mode':mode,'value':int(v.get())} if mode=='fixed' else {'mode':mode,'min':int(v.get()),'max':int(o.get())}
            else:s={'mode':mode,'value':v.get().strip()} if mode=='fixed' else {'mode':mode,'candidates':[x.strip() for x in v.get().split(',') if x.strip()]}
            c['asset_profiles'][kind][key]=s
        return c
