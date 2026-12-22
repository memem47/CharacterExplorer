import copy, json, os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import pose_genes as pg
import band_gui
import bands

class PosePanel:
    def __init__(self,parent,root,config,show_mode=True,lib=None):
        self.parent=parent;self.lib=pg.definition(lib);self.root=root;self.path=root/'pose_presets.json';self.custom={}
        if self.path.exists():
            self.custom=json.loads(self.path.read_text(encoding='utf-8-sig'))
            for axes in self.custom.values():pg.domains({'pose_control':{'mode':'advanced','axes':axes}},self.lib)
        self.mode=tk.StringVar(); self.rows={};self.name=tk.StringVar()
        if show_mode:
            top=ttk.Frame(parent);top.pack(fill='x',pady=4)
            ttk.Label(top,text='姿勢方式').pack(side='left');ttk.Combobox(top,textvariable=self.mode,values=['legacy','advanced'],state='readonly',width=12).pack(side='left',padx=5)
            ttk.Label(top,text='advanced=下の設定を使用 / legacy=旧ポーズ候補').pack(side='left')
        bar=ttk.Frame(parent);bar.pack(fill='x',pady=4)
        self.combo=ttk.Combobox(bar,textvariable=self.name,state='readonly',width=26);self.combo.pack(side='left');self.refresh()
        for label,cmd in [('適用',self.apply),('名前を付けて保存',self.save),('削除',self.delete)]:ttk.Button(bar,text=label,command=cmd).pack(side='left',padx=3)
        self.grid=ttk.Frame(parent);self.grid.pack(fill='both',expand=True)
        self.build_rows()
        ttk.Label(parent,text='fixedは1候補、randomは複数選択可。',wraplength=850).pack(anchor='w')
        self.set(pg.settings(config))
    def build_rows(self):
        grid=self.grid
        for child in grid.winfo_children():child.destroy()
        self.rows={};grid.columnconfigure(1,weight=1);grid.columnconfigure(3,weight=1)
        for i,k in enumerate(pg.AXES):
            f=ttk.LabelFrame(grid,text=pg.AXES[k],padding=4);f.grid(row=i//2,column=(i%2)*2,columnspan=2,sticky='nsew',padx=4,pady=3);grid.rowconfigure(i//2,weight=1)
            if k in pg.NUM:
                self.rows[k]=band_gui.Panel(f,pg.PRESETS['標準素体'][k],pg.axis_bands(k,self.lib))
            else:
                mode=tk.StringVar();ttk.Combobox(f,textvariable=mode,values=['random','fixed'],state='readonly',width=10).pack(side='left',anchor='n')
                panel=ttk.Frame(f);panel.pack(side='left',fill='both',expand=True);box=tk.Listbox(panel,selectmode='multiple',exportselection=False,height=3);box.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(panel,command=box.yview);scroll.pack(side='right',fill='y');box.config(yscrollcommand=scroll.set)
                keys=list(self.lib['options'][k]);self.rows[k]=(mode,box,keys)
                for x in keys:box.insert('end',self.lib['options'][k][x].get('label',x)+' / '+self.lib['options'][k][x]['prompt'])
                tools=ttk.Frame(panel);tools.pack(side='left',fill='y')
                ttk.Button(tools,text='全選択',width=7,command=lambda b=box,m=mode:(m.set('random'),b.selection_set(0,'end'))).pack()
                ttk.Button(tools,text='全解除',width=7,command=lambda b=box:b.selection_clear(0,'end')).pack()

    def refresh(self):
        keys=list(pg.PRESETS)+list(self.custom);self.combo.configure(values=keys)
        if self.name.get() not in keys:self.name.set(keys[0])
    def set(self,s,lib=None):
        if lib is not None and lib!=self.lib:self.lib=lib;self.build_rows()
        self.mode.set(s['mode'])
        for k,row in self.rows.items():
            a=s['axes'][k]
            if k in pg.NUM:row.set(a,pg.axis_bands(k,self.lib))
            else:
                row[0].set(a['mode'])
                box,keys=row[1:];box.selection_clear(0,'end');chosen=[a['value']] if a['mode']=='fixed' else a['candidates']
                for i,x in enumerate(keys):
                    if x in chosen:box.selection_set(i)
    def get(self):
        axes={}
        for k,row in self.rows.items():
            if k in pg.NUM:a=row.get()
            else:
                mode=row[0].get()
                box,keys=row[1:];selected=[keys[i] for i in box.curselection()]
                if not selected or (mode=='fixed' and len(selected)!=1):raise ValueError(pg.AXES[k]+': fixedは1候補、randomは1候補以上')
                a=pg.fixed(selected[0]) if mode=='fixed' else pg.rand(*selected)
            axes[k]=a
        pg.domains({'pose_control':{'mode':'advanced','axes':axes}},self.lib)
        return {'mode':self.mode.get(),'axes':axes}
    def apply(self):
        name=self.name.get();self.set({'mode':'advanced','axes':copy.deepcopy(self.custom[name] if name in self.custom else pg.PRESETS[name])})
        if getattr(self,'on_apply',None):self.on_apply()
    def persist(self,data):
        tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,self.path);self.custom=data;self.refresh()
    def save(self):
        try:
            axes=self.get()['axes'];name=simpledialog.askstring('姿勢プリセット','名前を入力')
            if not name or not name.strip():return
            name=name.strip()
            if name in pg.PRESETS:raise ValueError('組込みプリセットは上書きできません')
            if name in self.custom and not messagebox.askyesno('上書き','既存プリセットを上書きしますか？'):return
            self.persist({**self.custom,name:axes});self.name.set(name)
        except Exception as e:messagebox.showerror('プリセットエラー',str(e))
    def delete(self):
        name=self.name.get()
        if name not in self.custom:messagebox.showinfo('プリセット','組込みプリセットは削除できません');return
        if messagebox.askyesno('削除',name+' を削除しますか？'):
            try:self.persist({k:v for k,v in self.custom.items() if k!=name})
            except Exception as e:messagebox.showerror('プリセットエラー',str(e))
