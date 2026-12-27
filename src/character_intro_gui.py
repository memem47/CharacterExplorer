import tkinter as tk
from tkinter import ttk,messagebox
import character_intro as intro
import character_library as library
import settings,engine
import model_profiles
from pathlib import Path

def panel(parent,root,launch):
    d=intro.definitions(root)
    data=model_profiles.load(root)
    model=tk.StringVar(value=data['anime']['label'])
    model_key=lambda:next(k for k,v in data.items() if v['label']==model.get())
    ttk.Label(parent,text='使用モデル').pack(anchor='w')
    model_box=ttk.Combobox(parent,textvariable=model,values=[v['label'] for v in data.values()],state='readonly');model_box.pack(fill='x')
    name=tk.StringVar();count=tk.StringVar(value='1');seed=tk.StringVar()
    ttk.Label(parent,text='キャラクター名（ローカル保存・読込用）').pack(anchor='w')
    box=ttk.Combobox(parent,textvariable=name,values=library.listing(root))
    box.configure(postcommand=lambda:box.configure(values=library.listing(root)));box.pack(fill='x')
    ttk.Label(parent,text='外見・衣装プロンプト（英語）').pack(anchor='w')
    appearance=tk.Text(parent,height=5,wrap='word');appearance.pack(fill='x')
    ttk.Label(parent,text='追加Negative（任意）').pack(anchor='w')
    negative=tk.Text(parent,height=2,wrap='word');negative.pack(fill='x')
    loaded={'name':'','prompt':'','negative':''}
    def load(event=None):
        target=name.get().strip()
        if target not in library.listing(root):return
        previous=loaded['name']
        current=appearance.get('1.0','end-1c')
        try:
            data=library.load(target,root)
            if target==previous and data['prompt']==loaded['prompt'] and data.get('negative','')==loaded['negative']:return
            if (current.strip() and current!=loaded['prompt']) or negative.get('1.0','end-1c')!=loaded['negative']:
                if not messagebox.askyesno('未保存の編集','外見プロンプトの未保存の編集を破棄して切り替えますか？',parent=parent):
                    name.set(previous);return
            appearance.delete('1.0','end');appearance.insert('1.0',data['prompt'])
            negative.delete('1.0','end');negative.insert('1.0',data.get('negative',''))
            loaded.update(name=target,prompt=data['prompt'],negative=data.get('negative',''))
            name.set(target)
        except (OSError,ValueError,KeyError) as e:
            name.set(previous)
            messagebox.showerror('読込',str(e),parent=parent)
    box.bind('<<ComboboxSelected>>',load)
    box.bind('<Return>',load)
    box.bind('<FocusOut>',load)
    def save():
        try:
            n=name.get().strip()
            if not n:raise ValueError('名前を入力してください')
            exists=library.path_for(n,root).exists()
            if exists and not messagebox.askyesno('上書き','同名キャラクターを上書きしますか？',parent=parent):return
            library.save(n,appearance.get('1.0','end-1c'),root=root,overwrite=exists,negative=negative.get('1.0','end-1c'))
            name.set(n)
            loaded.update(name=n,prompt=appearance.get('1.0','end-1c'),negative=negative.get('1.0','end-1c'))
            box.configure(values=library.listing(root))
        except (OSError,ValueError) as e:messagebox.showerror('保存',str(e),parent=parent)
    row=ttk.Frame(parent);row.pack(fill='x')
    ttk.Label(row,text='登録済みの名前を選択すると自動読込').pack(side='left',padx=4)
    ttk.Button(row,text='名前を付けて保存',command=save).pack(side='left')
    axes=ttk.Frame(parent);axes.pack(fill='both',expand=True)
    def choices(title,keys,labels,initial):
        f=ttk.LabelFrame(axes,text=title,padding=4);f.pack(side='left',fill='both',expand=True)
        lst=tk.Listbox(f,selectmode='extended',exportselection=False,height=7)
        for k in keys:lst.insert('end',labels[k])
        for k in initial:
            if k in keys:lst.selection_set(keys.index(k))
        lst.pack(fill='both',expand=True)
        ttk.Button(f,text='全選択',command=lambda:lst.selection_set(0,'end')).pack(side='left')
        ttk.Button(f,text='全解除',command=lambda:lst.selection_clear(0,'end')).pack(side='left')
        return lst,keys,lambda:[keys[i] for i in lst.curselection()]
    style_list,style_keys,styles=choices('画風（複数=ランダム）',list(d['styles']),{k:k for k in d['styles']},[d['default_style']])
    _,_,poses=choices('姿勢（複数=ランダム）',list(d['poses']),{k:v['label'] for k,v in d['poses'].items()},['hand_on_hip'])
    previous=['anime'];memory={}
    def change_model(event=None):
        nonlocal d
        memory[previous[0]]=styles();key=model_key();d=intro.definitions(root,key)
        style_keys[:]=list(d['styles']);style_list.delete(0,'end')
        for i,k in enumerate(style_keys):
            style_list.insert('end',k)
            if k in memory.get(key,[d['default_style']]):style_list.selection_set(i)
        if not style_list.curselection():style_list.selection_set(0)
        previous[0]=key
    model_box.bind('<<ComboboxSelected>>',change_model)
    bg=tk.StringVar(value='white');row=ttk.Frame(parent);row.pack(fill='x')
    ttk.Label(row,text='背景ID').pack(side='left');ttk.Combobox(row,textvariable=bg,values=list(d['backgrounds']),state='readonly',width=10).pack(side='left')
    ttk.Label(row,text='枚数').pack(side='left');ttk.Entry(row,textvariable=count,width=6).pack(side='left')
    ttk.Label(row,text='探索Seed（空欄=ランダム）').pack(side='left');ttk.Entry(row,textvariable=seed,width=20).pack(side='left')
    def collect():
        s=dict(model_profile=model_key(),name=name.get(),character=appearance.get('1.0','end-1c'),negative=negative.get('1.0','end-1c'),styles=styles(),poses=poses(),background=bg.get(),count=int(count.get()),seed=seed.get().strip())
        intro.validate(s,d);return s
    def preview():
        try:
            s=collect();p,n=intro.prompt(s,d,s['styles'][0],s['poses'][0],settings.prompt_definition(root,'safety'))
            win=tk.Toplevel(parent);win.title('実際のプロンプト（先頭候補）')
            text=tk.Text(win,width=90,height=22,wrap='word');text.pack(fill='both',expand=True);text.insert('1.0','Positive:\n'+p+'\n\nNegative:\n'+n)
        except (OSError,ValueError) as e:messagebox.showerror('プレビュー',str(e),parent=parent)
    def generate():
        try:launch(collect())
        except (OSError,ValueError) as e:messagebox.showerror('紹介絵生成',str(e),parent=parent)
    row=ttk.Frame(parent);row.pack(fill='x')
    ttk.Button(row,text='プロンプト確認',command=preview).pack(side='left')
    ttk.Button(row,text='キャラ紹介絵を生成',command=generate).pack(side='left')
    ttk.Label(parent,text='単独・全身・文字/UIなし。1024×1536 / 32 Steps / CFGはモデル別。姿勢はプロンプトによる指定です。').pack(anchor='w')
