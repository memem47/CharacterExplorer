"""Single entry point for common settings; advanced tabs retain original editors."""
import tkinter as tk
from tkinter import ttk
import quick_settings as qs
import assets

class Panel:
    def __init__(self,parent,c,lib,asset_panel,quality_var,count_var,quality_labels):
        self.lib=lib;self.assets=asset_panel
        self.pose=tk.StringVar();self.outfit=tk.StringVar();self.mech=tk.StringVar()
        self.kind=tk.StringVar();self.style=tk.StringVar()
        self.char_rows=[]
        parent.columnconfigure(1,weight=1)
        def combo(row,label,var,values,char=False):
            a=ttk.Label(parent,text=label);a.grid(row=row,column=0,sticky='w',padx=8,pady=8)
            b=ttk.Combobox(parent,textvariable=var,values=values,state='readonly',width=32);b.grid(row=row,column=1,sticky='ew',padx=8,pady=8)
            if char:self.char_rows.extend((a,b))
            return b
        k=combo(0,'生成対象',self.kind,list(assets.LABELS.values()))
        s=combo(1,'画風',self.style,list(assets.STYLE_LABELS.values()))
        combo(2,'画質',quality_var,list(quality_labels.values()))
        ttk.Label(parent,text='生成枚数').grid(row=3,column=0,sticky='w',padx=8,pady=8)
        ttk.Entry(parent,textvariable=count_var,width=12).grid(row=3,column=1,sticky='w',padx=8)
        combo(4,'姿勢スタイル（テーマ込み）',self.pose,[*qs.POSES,qs.CUSTOM],True)
        combo(5,'衣装スタイル',self.outfit,[*qs.OUTFITS,qs.CUSTOM],True)
        combo(6,'機械化スタイル',self.mech,[*qs.MECH,qs.CUSTOM],True)
        self.hint=tk.StringVar()
        ttk.Label(parent,textvariable=self.hint,wraplength=850).grid(row=7,column=0,columnspan=2,sticky='w',padx=8,pady=12)
        k.bind('<<ComboboxSelected>>',self.change);s.bind('<<ComboboxSelected>>',self.change)
        for v in (asset_panel.kind,asset_panel.style):v.trace_add('write',self.sync)
        self.set(c,lib)
    def change(self,event=None):
        self.assets.kind.set(next(k for k,v in assets.LABELS.items() if v==self.kind.get()))
        self.assets.style.set(next(k for k,v in assets.STYLE_LABELS.items() if v==self.style.get()))
    def sync(self,*args):
        kind=self.assets.kind.get();style=self.assets.style.get()
        self.kind.set(assets.LABELS.get(kind,kind));self.style.set(assets.STYLE_LABELS.get(style,style))
        for widget in self.char_rows:
            if kind=='character':widget.grid()
            else:widget.grid_remove()
        self.hint.set('姿勢・衣装・機械化はここで一括指定。細かく調整する場合は個別設定を選び、詳細設定を開いてください。' if kind=='character' else '装備の形状・色・材質・品質は「装備」タブで設定します。')
    def set(self,c,lib):
        self.lib=lib
        p,o,m=qs.infer(c,lib);self.pose.set(p);self.outfit.set(o);self.mech.set(m);self.sync()
    def apply(self,c,lib):
        return qs.apply(c,lib,self.pose.get(),self.outfit.get(),self.mech.get())
