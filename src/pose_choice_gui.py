"""One radio selection and three independent editors."""
import copy
import tkinter as tk
from tkinter import ttk
import pose_genes as pg
import pose_gui
import pose_selection as selection

class CandidatePanel:
    def __init__(self,parent):
        self.mode=tk.StringVar()
        bar=ttk.Frame(parent);bar.pack(fill='x')
        ttk.Combobox(bar,textvariable=self.mode,values=('fixed','random'),state='readonly',width=10).pack(side='left')
        ttk.Button(bar,text='全選択',command=self.all).pack(side='left')
        ttk.Button(bar,text='全解除',command=lambda:self.box.selection_clear(0,'end')).pack(side='left')
        frame=ttk.Frame(parent);frame.pack(fill='both',expand=True)
        self.box=tk.Listbox(frame,selectmode='multiple',exportselection=False,height=12)
        self.box.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(frame,command=self.box.yview);scroll.pack(side='right',fill='y')
        self.box.configure(yscrollcommand=scroll.set)
        self.keys=[]
    def all(self):
        self.mode.set('random');self.box.selection_set(0,'end')
    def set(self,s,items):
        self.mode.set(s['mode']);self.keys=list(items);self.box.delete(0,'end')
        chosen=selection.values(s)
        for i,k in enumerate(self.keys):
            self.box.insert('end',items[k])
            if k in chosen:self.box.selection_set(i)
    def get(self):
        keys=[self.keys[i] for i in self.box.curselection()]
        mode=self.mode.get()
        if not keys or (mode=='fixed' and len(keys)!=1):raise ValueError('姿勢候補: fixedは1候補、randomは1候補以上')
        return {'mode':'fixed','value':keys[0]} if mode=='fixed' else {'mode':'random','candidates':keys}

class Panel:
    def __init__(self,parent,root,c,lib):
        self.method=tk.StringVar()
        bar=ttk.LabelFrame(parent,text='姿勢の生成方式（1つ選択）',padding=6);bar.pack(fill='x')
        for key,label in [('legacy','旧ポーズ候補（pose）'),('whole','全身姿勢ライブラリ'),('independent','部位別姿勢（independent）')]:
            ttk.Radiobutton(bar,text=label,value=key,variable=self.method,command=self.refresh).pack(side='left',padx=8)
        self.note=tk.StringVar()
        ttk.Label(parent,textvariable=self.note,wraplength=1000).pack(fill='x',pady=5)
        self.frames={k:ttk.Frame(parent) for k in ('legacy','whole','independent')}
        self.legacy=CandidatePanel(self.frames['legacy'])
        self.whole=CandidatePanel(self.frames['whole'])
        self.axes=pose_gui.PosePanel(self.frames['independent'],root,c,show_mode=False,lib=lib.get('independent_pose'))
        self.set(c,lib)
    def refresh(self):
        for k,f in self.frames.items():
            f.pack_forget()
            if k==self.method.get():f.pack(fill='both',expand=True)
        self.note.set({'legacy':'旧ポーズ候補から1つ選択します。','whole':'全身姿勢から1つ選択します。','independent':'腕・脚・重心などを個別に抽選します。'}[self.method.get()])
    def set(self,c,lib):
        self.saved=copy.deepcopy(c)
        self.legacy.set(c['pose'],{k:k+' | '+', '.join(v.get('positive_add',[])) for k,v in lib['pose'].items()})
        self.whole.set(selection.whole_settings(c,lib['action_pose']),{k:v['group']+' | '+k+' | '+v['prompt'] for k,v in lib['action_pose'].items()})
        self.axes.set(pg.settings(c),lib.get('independent_pose'))
        self.method.set(selection.infer(c));self.refresh()
        old=selection.values(c['action_pose'])
        if 'independent' in old and len(old)>1:self.note.set('旧設定は混合方式でした。全身姿勢を初期選択しました。必要に応じて部位別姿勢に切り替えてください。')
    def get(self,c):
        method=self.method.get()
        # Inactive invalid drafts must not block generation; retain their last valid values.
        def read(panel,fallback,active):
            try:return panel.get()
            except (ValueError,KeyError):
                if active:raise
                return copy.deepcopy(fallback)
        legacy=read(self.legacy,self.saved['pose'],method=='legacy')
        whole=read(self.whole,self.saved.get('gui_whole_pose',selection.whole_settings(self.saved,{k:{} for k in self.whole.keys})),method=='whole')
        axes=read(self.axes,pg.settings(self.saved),method=='independent')['axes']
        return selection.apply(c,method,legacy,whole,axes)
