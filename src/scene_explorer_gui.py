"""Independent SceneExplorer GUI, sharing gallery, lock and generation infrastructure."""
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox
import scene_explorer as se
import explorer
import profiles
import gallery_gui
import ui_lock
import resume
import scene_face
from paths import ROOT

def gui():
    lib=se.definitions();state=se.load_state()
    win=tk.Tk();win.title('SceneExplorer v0.4');win.geometry('1150x850')
    lock=ui_lock.Lock(win);events=queue.Queue();worker=None;stop=None
    book=ttk.Notebook(win);book.pack(fill='both',expand=True)
    chars=ttk.Frame(book,padding=10);scene=ttk.Frame(book,padding=10);settings=ttk.Frame(book,padding=10);images=ttk.Frame(book)
    for tab,label in ((chars,'登場人物'),(scene,'シーン・構図'),(settings,'生成条件'),(images,'画像・評価')):book.add(tab,text=label)
    fields={};boxes={}
    for i,role in enumerate(('a','b')):
        f=ttk.LabelFrame(chars,text='人物 '+role.upper(),padding=10);f.grid(row=0,column=i,sticky='nsew',padx=5);chars.columnconfigure(i,weight=1)
        ttk.Label(f,text='名前付き設定（空欄なら自由記述）').pack(anchor='w')
        v=tk.StringVar(value=state.get(role+'_profile',''));fields[role+'_profile']=v
        ttk.Combobox(f,textvariable=v,values=['']+profiles.listing(),state='readonly').pack(fill='x')
        for key,label in ((role,'自由記述（英語）'),(role+'_extra','追加の特徴・装備・姿勢（英語）')):
            ttk.Label(f,text=label).pack(anchor='w',pady=(12,3))
            t=tk.Text(f,height=6,wrap='word');t.insert('1.0',state.get(key,''));t.pack(fill='x');fields[key]=t
    ttk.Label(chars,text='名前付き設定は外見のみ抽選します。単独人物向けの姿勢・背景・装備・画風は引き継ぎません。',wraplength=950).grid(row=1,column=0,columnspan=2,sticky='w',pady=12)
    for i,(key,label) in enumerate(zip(se.AXES,('相互作用','構図','背景','照明','画風'))):
        f=ttk.LabelFrame(scene,text=label,padding=5);f.grid(row=i//2,column=i%2,sticky='nsew',padx=4,pady=4);scene.columnconfigure(i%2,weight=1)
        box=tk.Listbox(f,selectmode='multiple',exportselection=False,height=min(10,len(lib[key])));scroll=ttk.Scrollbar(f,command=box.yview);box.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');box.pack(fill='both',expand=True)
        names=list(lib[key]);boxes[key]=(box,names)
        for j,n in enumerate(names):
            box.insert('end',n)
            if n in state.get(key,[]):box.selection_set(j)
        ttk.Button(f,text='全選択',command=lambda b=box:b.selection_set(0,'end')).pack(side='left')
        ttk.Button(f,text='全解除',command=lambda b=box:b.selection_clear(0,'end')).pack(side='left')
    ttk.Label(scene,text='1候補なら固定、複数候補なら均等ランダム抽選').grid(row=3,column=0,columnspan=2,sticky='w')
    for i,(key,label) in enumerate((('count','生成枚数'),('seed','探索Seed（空欄=ランダム）'),('width','幅'),('height','高さ'),('quality','画質'))):
        ttk.Label(settings,text=label).grid(row=i,column=0,sticky='w',pady=5)
        v=tk.StringVar(value=str(state[key]));fields[key]=v
        widget=ttk.Combobox(settings,textvariable=v,values=('low','standard','high','ultra'),state='readonly') if key=='quality' else ttk.Entry(settings,textvariable=v)
        widget.grid(row=i,column=1,sticky='ew')
    for i,(label,w,h) in enumerate((('横長 3:2',1216,832),('横長 16:9',1344,768),('正方形',1024,1024),('縦長',832,1216))):
        ttk.Button(settings,text=label,command=lambda w=w,h=h:(fields['width'].set(str(w)),fields['height'].set(str(h)))).grid(row=6,column=i,padx=3)
    ttk.Label(settings,text='ComfyUI接続・チェックポイント・CFG・Steps・GPU冷却・保存設定はCharacterExplorerの保存済み共通設定を使用。画質による解像度倍率も共通。',wraplength=850).grid(row=7,column=0,columnspan=4,sticky='w')
    ttk.Label(settings,text='追加ネガティブ（英語・任意）').grid(row=8,column=0,sticky='w')
    negative=tk.Text(settings,height=4,width=65,wrap='word');negative.insert('1.0',state.get('negative_extra',''));negative.grid(row=9,column=0,columnspan=4,sticky='ew');fields['negative_extra']=negative
    face=ttk.LabelFrame(settings,text='FaceDetailer（SceneExplorer専用）',padding=5);face.grid(row=10,column=0,columnspan=4,sticky='ew',pady=6)
    for key,label in (('face_enabled','顔補正'),('face_denoise','補正強度 denoise'),('face_model','検出モデル')):
        v=tk.StringVar(value=str(state[key]));fields[key]=v
        ttk.Label(face,text=label).pack(side='left')
        if key=='face_enabled':ttk.Combobox(face,textvariable=v,values=('False','True'),state='readonly',width=7).pack(side='left',padx=3)
        else:ttk.Entry(face,textvariable=v,width=23 if key=='face_model' else 6).pack(side='left',padx=3)
    preset_data=se.presets()
    preset_var=tk.StringVar(value=preset_data['default'])
    def load_sample():
        try:sample=se.sample_state(lib,preset_var.get())
        except Exception as exc:messagebox.showerror('プリセット',str(exc),parent=win);return
        for k,v in fields.items():
            value=str(sample.get(k,''))
            if isinstance(v,tk.Text):v.delete('1.0','end');v.insert('1.0',value)
            else:v.set(value)
        for k,(box,names) in boxes.items():
            box.selection_clear(0,'end')
            for i,name in enumerate(names):
                if name in sample[k]:box.selection_set(i)
        status.set('プリセットを読み込みました（未保存）: '+preset_var.get())
    preset_bar=ttk.Frame(chars);preset_bar.grid(row=2,column=0,columnspan=2,sticky='w')
    ttk.Label(preset_bar,text='サンプル設定').pack(side='left')
    ttk.Combobox(preset_bar,textvariable=preset_var,values=list(preset_data['presets']),state='readonly',width=32).pack(side='left',padx=4)
    ttk.Button(preset_bar,text='読込',command=load_sample).pack(side='left')
    gallery=gallery_gui.Gallery(images,ROOT,lambda folder=None:[(p,m) for p,m in explorer.catalog(folder) if m.get('asset_type')=='scene'],explorer.rate)
    def compare_face():
        item=gallery.selected()
        if item:scene_face.compare(win,*item)
    ttk.Button(images,text='顔補正前後を比較',command=compare_face).pack(side='bottom',fill='x')
    status=tk.StringVar(value='準備完了');bar=ttk.Frame(win,padding=6);bar.pack(fill='x')
    ttk.Label(win,textvariable=status,wraplength=1000).pack(fill='x')
    def collect():
        s={k:(v.get('1.0','end-1c') if isinstance(v,tk.Text) else v.get()) for k,v in fields.items()}
        for k in ('count','width','height'):s[k]=int(s[k])
        s['face_enabled']=s['face_enabled']=='True';s['face_denoise']=float(s['face_denoise'])
        for k,(b,names) in boxes.items():s[k]=[names[i] for i in b.curselection()]
        se.validate(s,lib);return s
    def save():
        try:se.save_state(collect());status.set('設定を保存しました')
        except Exception as e:messagebox.showerror('設定',str(e),parent=win)
    def preview():
        try:
            p,n=se.preview(collect());d=tk.Toplevel(win);d.title('プロンプト確認');d.geometry('850x500')
            t=tk.Text(d,wrap='word');t.pack(fill='both',expand=True);t.insert('1.0','Positive\n'+p+'\n\nNegative\n'+n)
        except Exception as e:messagebox.showerror('確認',str(e),parent=win)
    def progress(n,total):events.put(('status',f'{n}/{total}枚完了'))
    def gpu(msg):events.put(('status',msg))
    def saved(p,m,stamp):events.put(('image',(p,m,stamp)))
    def launch(dry=False,resuming=False):
        nonlocal worker,stop
        if worker is not None and worker.is_alive():return
        try:s=collect() if not resuming else None
        except Exception as e:messagebox.showerror('生成設定',str(e),parent=win);return
        stop=threading.Event();status.set('処理中')
        def work():
            try:
                if resuming:
                    folder=se.image_store.directory(ROOT)
                    _,manifest,_,_=resume.inspect(folder)
                    if 'scene_settings' not in manifest:raise ValueError('最新の再開対象はSceneExplorerの計画ではありません')
                    c=se.settings.resolve(ROOT)
                    _,plans=resume.run(folder,stop,progress,ROOT,gpu_config=c.get('gpu_cooling'),on_gpu=gpu,on_image_saved=saved)
                else:plans=se.generate(s,stop,progress,gpu,saved,dry=dry)
                done=sum(m.get('status')=='completed' for m in plans)
                events.put(('status',f'計画 {len(plans)}枚' if dry else f'完了 {done}/{len(plans)}枚'))
            except Exception as e:events.put(('status','エラー: '+str(e)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    for label,fn in (('ランダム生成',launch),('途中終了',lambda:stop.set() if stop else None),('生成再開',lambda:launch(resuming=True)),('Dry-run',lambda:launch(True)),('プロンプト確認',preview),('設定保存',save),('操作ロック',lock.lock)):
        ttk.Button(bar,text=label,command=fn).pack(side='left',padx=2)
    def poll():
        try:
            while True:
                kind,data=events.get_nowait()
                if kind=='image':gallery.add_saved(*data)
                else:status.set(data)
        except queue.Empty:pass
        gallery.flush_updates(not lock.locked and book.select()==str(images));win.after(200,poll)
    def close():
        if lock.locked:return
        if stop:stop.set()
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);win.after(200,poll);win.mainloop()
    if worker is not None and worker.is_alive():worker.join()
