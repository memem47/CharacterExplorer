"""Shared search controls; saved filters contain local user data only."""
import tkinter as tk
from tkinter import ttk, simpledialog,messagebox
import gallery_model as model
import settings,engine

class Search:
    def __init__(self,parent,root,apply,query=None):
        self.path=root/'gallery_searches.json';self.apply=apply
        self.query=query if query is not None else tk.StringVar(master=parent)
        self.logic=tk.StringVar(master=parent,value='and')
        self.scopes={k:tk.BooleanVar(master=parent,value=k in model.DEFAULT_SCOPES) for k in model.SEARCH_SCOPES}
        self.checkpoint=tk.StringVar(master=parent,value='all');self.distance=tk.StringVar(master=parent,value='all');self.shot=tk.StringVar(master=parent,value='all')
        row=ttk.Frame(parent);row.pack(fill='x')
        ttk.Label(row,text='キーワード').pack(side='left')
        e=ttk.Entry(row,textvariable=self.query);e.pack(side='left',fill='x',expand=True);e.bind('<Return>',lambda e:apply())
        ttk.Button(row,text='検索',command=apply).pack(side='left')
        ttk.Button(row,text='条件解除',command=self.clear).pack(side='left')
        ttk.Button(row,text='条件保存',command=self.save).pack(side='left')
        ttk.Button(row,text='条件読込',command=self.load).pack(side='left')
        row=ttk.Frame(parent);row.pack(fill='x')
        for k,label in [('label','実験名・ラベル'),('positive','Positive'),('negative','Negative'),('character','キャラ名'),('genes','詳細設定')]:
            ttk.Checkbutton(row,text=label,variable=self.scopes[k],command=apply).pack(side='left')
        cb=ttk.Combobox(row,textvariable=self.logic,values=('and','or'),width=5,state='readonly');cb.pack(side='left');cb.bind('<<ComboboxSelected>>',lambda e:apply())
        row=ttk.Frame(parent);row.pack(fill='x')
        for label,var,values in [('モデル',self.checkpoint,('all','unknown')),('撮影範囲',self.distance,('all','顔アップ','胸上','腰上','膝上','全身','広め全身','unknown')),('視点',self.shot,('all','first','third','unknown'))]:
            ttk.Label(row,text=label).pack(side='left')
            cb=ttk.Combobox(row,textvariable=var,values=values,width=30 if label=='モデル' else 10,state='readonly');cb.pack(side='left');cb.bind('<<ComboboxSelected>>',lambda e:apply())
            if label=='モデル':self.models=cb
        self.parent=parent
    def update_models(self,items):
        self.models.configure(values=tuple(['all','unknown']+sorted({str(m['checkpoint']) for _,m in items if m.get('checkpoint') and m['checkpoint'] not in ('all','unknown')})))
    def options(self):
        return dict(logic=self.logic.get(),scopes=tuple(k for k,v in self.scopes.items() if v.get()),checkpoint=self.checkpoint.get(),distance=self.distance.get(),shot=self.shot.get())
    def reset(self):
        self.query.set('');self.logic.set('and')
        for k,v in self.scopes.items():v.set(k in model.DEFAULT_SCOPES)
        for v in (self.checkpoint,self.distance,self.shot):v.set('all')
    def clear(self):
        self.reset();self.apply()
    def records(self):
        try:return settings.read(self.path)
        except FileNotFoundError:return {}
    def save(self):
        name=simpledialog.askstring('検索条件保存','名前',parent=self.parent)
        if not name:return
        try:
            data=self.records()
            if name in data and not messagebox.askyesno('上書き','同名条件を上書きしますか？',parent=self.parent):return
            data[name]=dict(query=self.query.get(),**self.options());engine.save_json(self.path,data)
        except Exception as e:messagebox.showerror('検索条件',str(e),parent=self.parent)
    def load(self):
        try:
            data=self.records()
            if not data:return
            win=tk.Toplevel(self.parent);win.title('検索条件読込')
            name=tk.StringVar(master=win,value=next(iter(data)))
            ttk.Combobox(win,textvariable=name,values=list(data),state='readonly').pack(fill='x')
            def choose():
                d=data[name.get()];self.reset();self.query.set(d.get('query',''));self.logic.set(d.get('logic','and'))
                for k,v in self.scopes.items():v.set(k in d.get('scopes',model.DEFAULT_SCOPES))
                for k in ('checkpoint','distance','shot'):getattr(self,k).set(d.get(k,'all'))
                win.destroy();self.apply()
            ttk.Button(win,text='読込',command=choose).pack();win.transient(self.parent.winfo_toplevel());win.grab_set()
        except Exception as e:messagebox.showerror('検索条件',str(e),parent=self.parent)
