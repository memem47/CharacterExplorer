import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import prompt_composer as pc

def panel(parent,root,launch):
    book=ttk.Notebook(parent);book.pack(fill='both',expand=True)
    controls={};loaded={}
    def read(k):
        v=controls[k]
        return {**loaded.get(k,{}),**{key:w.get('1.0','end-1c') for key,w in v['fields'].items()},'enabled':v['enabled'].get()}
    def fill(k,name,ask=True):
        v=controls[k]
        if ask and k in loaded and read(k)!=loaded[k]:
            if not messagebox.askyesno('未保存の編集','編集を破棄して読み込みますか？',parent=parent):
                v['name'].set(v.get('previous',''));return
        data={**pc.presets(root)[k][name]};data.setdefault('enabled',True)
        for key,w in v['fields'].items():
            w.delete('1.0','end');w.insert('1.0',data.get(key,''))
            data.setdefault(key,'')
        v['enabled'].set(data['enabled']);v['name'].set(name);v['previous']=name;loaded[k]=data
    def load(k):
        try:
            name=controls[k]['name'].get()
            before=loaded.get(k)
            if k=='character' and name in pc.presets(root)['outfit'] and 'outfit' in loaded and read('outfit')!=loaded['outfit']:
                if not messagebox.askyesno('未保存の衣装','衣装の編集も破棄して読み込みますか？',parent=parent):
                    controls[k]['name'].set(controls[k].get('previous',''));return
            fill(k,name)
            if k=='character' and loaded.get(k) is not before and loaded[k].get('library_name') and name in pc.presets(root)['outfit']:
                fill('outfit',name,False)
        except Exception as e:messagebox.showerror('読込',str(e),parent=parent)
    def save(k,new):
        try:
            name=controls[k]['name'].get()
            if new:name=simpledialog.askstring('名前を付けて保存','保存名',parent=parent)
            if not name:return
            exists=name in pc.presets(root)[k]
            if exists and not messagebox.askyesno('上書き',name+' を合成用プリセットとして上書きしますか？',parent=parent):return
            pc.save(k,name,read(k),root,overwrite=exists);fill(k,name,False)
        except Exception as e:messagebox.showerror('保存',str(e),parent=parent)
    for k in pc.AXES:
        page=ttk.Frame(book,padding=6);book.add(page,text=pc.LABELS[k])
        name=tk.StringVar();enabled=tk.BooleanVar(value=True)
        bar=ttk.Frame(page);bar.pack(fill='x')
        box=ttk.Combobox(bar,textvariable=name,state='readonly',width=40);box.pack(side='left',fill='x',expand=True)
        box.configure(postcommand=lambda k=k,b=box:b.configure(values=list(pc.presets(root)[k])))
        box.bind('<<ComboboxSelected>>',lambda e,k=k:load(k))
        ttk.Checkbutton(bar,text='使用',variable=enabled).pack(side='left')
        fields={}
        for key,label,height in [('positive','Positive',5),('negative','Negative',4),('positive_remove','Positive remove',2),('negative_remove','Negative remove',2)]:
            ttk.Label(page,text=label).pack(anchor='w')
            w=tk.Text(page,height=height,wrap='word');w.pack(fill='both',expand=True);fields[key]=w
        controls[k]=dict(name=name,enabled=enabled,fields=fields)
        row=ttk.Frame(page);row.pack(fill='x')
        for label,fn in [('再読込',lambda k=k:load(k)),('上書き保存',lambda k=k:save(k,False)),('名前を付けて保存',lambda k=k:save(k,True))]:
            ttk.Button(row,text=label,command=fn).pack(side='left')
        names=list(pc.presets(root)[k]);box.configure(values=names)
        default={'view':'一人称・全身','style':'厳選・標準（Y08）','pose':'P01 正面・自然な立ち姿'}.get(k)
        if names:fill(k,default if default in names else names[0],False)
    # Initial selection is empty; explicit character selection loads paired outfit.
    final=ttk.Frame(book,padding=6);book.add(final,text='最終プロンプト')
    output=tk.Text(final,wrap='word');output.pack(fill='both',expand=True)
    count=tk.StringVar(value='1');seed=tk.StringVar()
    def collect():
        parts={k:read(k) for k in pc.AXES}
        if not parts['character']['enabled'] or not parts['character']['positive'].strip():raise ValueError('キャラクターを入力してください')
        if not parts['view']['enabled']:raise ValueError('視点は有効にしてください')
        result=pc.compose(parts,root)
        return dict(components=parts,composition=result,names={k:controls[k]['name'].get() for k in pc.AXES},count=int(count.get()),seed=seed.get().strip())
    def preview():
        try:
            s=collect();r=s['composition'];output.delete('1.0','end')
            output.insert('1.0','Positive:\n'+r['positive']+'\n\nNegative:\n'+r['negative']+'\n\n正負重複: '+', '.join(r['conflicts'])+'\n\n調整履歴:\n'+'\n'.join(r['trace']))
            book.select(final);return s
        except Exception as e:messagebox.showerror('合成',str(e),parent=parent)
    def generate():
        s=preview()
        if s is None:return
        if s['composition']['conflicts'] and not messagebox.askyesno('矛盾確認','正負に同じタグがあります。生成しますか？',parent=parent):return
        try:launch(s)
        except Exception as e:messagebox.showerror('生成',str(e),parent=parent)
    def help_window():
        win=tk.Toplevel(parent);win.title('プロンプト合成ヘルプ');w=tk.Text(win,width=95,height=24,wrap='word');w.pack(fill='both',expand=True);w.insert('1.0',pc.HELP);w.configure(state='disabled')
    row=ttk.Frame(parent);row.pack(fill='x')
    for label,var,width in [('枚数',count,5),('探索Seed（空欄=ランダム）',seed,18)]:
        ttk.Label(row,text=label).pack(side='left');ttk.Entry(row,textvariable=var,width=width).pack(side='left')
    for label,fn in [('最終プロンプト確認',preview),('ヘルプ',help_window),('生成',generate)]:
        ttk.Button(row,text=label,command=fn).pack(side='left')

    def snapshot():
        return {k:read(k) for k in pc.AXES}
    def apply_ai(parts,axes):
        for k in axes:
            data=parts[k];v=controls[k]
            for key,w in v['fields'].items():
                w.delete('1.0','end');w.insert('1.0',data[key])
            v['enabled'].set(data['enabled'])
            # Keep metadata separate from saved presets; do not overwrite any file.
            loaded[k]={**data,'enabled':True}
            v['name'].set('');v['previous']=''
        preview()
    return snapshot,apply_ai
