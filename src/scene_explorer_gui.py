"""Independent SceneExplorer GUI, sharing gallery, lock and generation infrastructure."""
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import scene_explorer as se
import scene_profiles
import scene_camera as camera
import scene_single as single
import explorer
import profiles
import character_library
import character_manager_gui
import gallery_gui
import ui_lock
import app_startup
import temp_settings_gui
import scene_style_study
import character_intro
import character_intro_gui
import model_profiles
import resume
import scene_comparison as comparison
import os
from paths import ROOT

def main_layout(win,status):
    """Reserve the footer independently of the notebook's requested size."""
    win.columnconfigure(0,weight=1)
    win.rowconfigure(0,weight=1,minsize=0)
    win.rowconfigure(1,weight=0)
    footer=ttk.Frame(win,padding=(6,4))
    footer.grid(row=1,column=0,sticky='ew')
    footer.columnconfigure(0,weight=1)
    bar=ttk.Frame(footer);bar.grid(row=0,column=0,columnspan=2,sticky='ew')
    for col in range(4):bar.columnconfigure(col,weight=1)
    ttk.Entry(footer,textvariable=status,state='readonly').grid(row=1,column=0,sticky='ew',pady=(3,0))
    ttk.Button(footer,text='状態詳細',command=lambda:messagebox.showinfo('処理状態',status.get(),parent=win)).grid(row=1,column=1,padx=(4,0),pady=(3,0))
    book=ttk.Notebook(win);book.grid(row=0,column=0,sticky='nsew')
    return book,bar

def gui():
    win=tk.Tk();win.title('SceneExplorer v0.13')
    if not app_startup.authenticate(win):return
    try:
        lib=se.definitions();state=se.load_state()
        if not app_startup.prepare(win,se.settings.resolve(ROOT)['server']):win.destroy();return
    except Exception as exc:
        messagebox.showerror('起動エラー',str(exc),parent=win);win.destroy();return
    win.geometry('1150x850');win.minsize(800,600);win.deiconify()
    lock=ui_lock.Lock(win);events=queue.Queue();worker=None;stop=None
    status=tk.StringVar(value='準備完了');book,bar=main_layout(win,status)
    chars=ttk.Frame(book,padding=10);scene=ttk.Frame(book,padding=10);settings=ttk.Frame(book,padding=10);images=ttk.Frame(book)
    for tab,label in ((chars,'登場人物'),(scene,'シーン・構図'),(settings,'生成条件'),(images,'画像・評価')):book.add(tab,text=label)
    temp_tab=ttk.Frame(book,padding=12);book.add(temp_tab,text='ComfyUI設定')
    temp_settings_gui.panel(temp_tab,ROOT,lambda:worker is not None and worker.is_alive())
    temp_update=temp_settings_gui.counter(bar,grid=True)
    fields={};boxes={};char_frames={};axis_frames={}
    model=tk.StringVar(value=state.get('model_profile','anime'))
    model_data=lib['model_profiles']
    model_label=tk.StringVar(value=model_data[model.get()]['label'])
    style_memory={model.get():state['style']}
    def refresh_styles(previous=None,selected=None):
        box,names=boxes['style']
        if previous is not None:style_memory[previous]=[names[i] for i in box.curselection()]
        names=list(model_profiles.styles(lib['style'],model.get(),model_data))
        chosen=selected if selected is not None else style_memory.get(model.get(),[])
        box.delete(0,'end')
        for i,n in enumerate(names):
            box.insert('end',n)
            if n in chosen:box.selection_set(i)
        if not box.curselection():box.selection_set(0)
        boxes['style']=(box,names)
    def change_model(event=None):
        old=model.get()
        model.set(next(k for k,v in model_data.items() if v['label']==model_label.get()))
        refresh_styles(old)
    single_tab=ttk.Frame(book);book.add(single_tab,text='一人称詳細設定')
    single_book=ttk.Notebook(single_tab);single_book.pack(fill='both',expand=True)
    single_controls={};single_frames={};single_pages={}
    for group,items in single.GROUPS.items():
        page=ttk.Frame(single_book,padding=8);single_book.add(page,text=group);single_pages[group]=page
        canvas=tk.Canvas(page,highlightthickness=0);scroll=ttk.Scrollbar(page,orient='vertical',command=canvas.yview);canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        inner=ttk.Frame(canvas);window=canvas.create_window((0,0),window=inner,anchor='nw')
        inner.bind('<Configure>',lambda e,c=canvas:c.configure(scrollregion=c.bbox('all')))
        canvas.bind('<Configure>',lambda e,c=canvas,w=window:c.itemconfigure(w,width=e.width))
        for i,(key,label) in enumerate(items.items()):
            row=i//2;col=(i%2)*2
            f=ttk.LabelFrame(inner,text=label,padding=4);f.grid(row=row,column=col,sticky='nsew',padx=3,pady=3);inner.columnconfigure(col,weight=1);single_frames[key]=f
            cfg=state['single_settings'][key];enabled=tk.BooleanVar(value=cfg['enabled'])
            ttk.Checkbutton(f,text='有効',variable=enabled).pack(anchor='w')
            opts=single.choices(lib['single_rules'],key);lst=None
            if opts:
                lst=tk.Listbox(f,height=min(16 if group=='対人アクション' else 8 if group=='表情' else 4,len(opts)),selectmode='multiple',exportselection=False)
                scroll_list=ttk.Scrollbar(f,command=lst.yview);lst.configure(yscrollcommand=scroll_list.set);scroll_list.pack(side='right',fill='y');lst.pack(fill='x')
                selection_bar=ttk.Frame(f);selection_bar.pack(fill='x',pady=(3,0))
                ttk.Button(selection_bar,text='全選択',command=lambda b=lst:b.selection_set(0,'end')).pack(side='left')
                ttk.Button(selection_bar,text='全解除',command=lambda b=lst:b.selection_clear(0,'end')).pack(side='left',padx=(4,0))
                for j,v in enumerate(opts):
                    display=lib['single_rules'][key][v].get('label',v)+'  /  '+v if key=='first_person_action' else str(v)
                    lst.insert('end',display)
                    if v in cfg['values']:lst.selection_set(j)
            single_controls[key]=(enabled,lst,opts)
    ttk.Label(single_tab,text='撮影範囲内だけ表示。OFFは不適用。複数候補はランダム。顔アップは詳細設定のみ。胸上の自由記述は明示ON。').pack(anchor='w')
    buttons=ttk.Frame(single_tab);buttons.pack(fill='x')
    for label,value in (('全ON',True),('全OFF',False)):
        ttk.Button(buttons,text=label,command=lambda v=value:[item[0].set(v) for item in single_controls.values()]).pack(side='left')
    for i,role in enumerate(('a','b')):
        f=ttk.LabelFrame(chars,text='人物 '+role.upper(),padding=10);f.grid(row=0,column=i,sticky='nsew',padx=5);chars.columnconfigure(i,weight=1)
        char_frames[role]=f
        ttk.Label(f,text='名前付き設定（空欄なら自由記述）').pack(anchor='w')
        v=tk.StringVar(value=state.get(role+'_profile',''));fields[role+'_profile']=v
        ttk.Combobox(f,textvariable=v,values=['']+profiles.listing(),state='readonly').pack(fill='x')
        character_name=tk.StringVar()
        ttk.Label(f,text='登録キャラクター（自由記述へ読み込む）').pack(anchor='w',pady=(8,0))
        character_box=ttk.Combobox(f,textvariable=character_name,state='readonly',values=character_library.listing())
        character_box.configure(postcommand=lambda box=character_box:box.configure(values=character_library.listing()))
        character_box.pack(fill='x')
        def load_character(r=role,n=character_name):
            try:
                data=character_library.load(n.get());t=fields[r]
                if t.get('1.0','end-1c').strip() and not messagebox.askyesno('読込確認','人物の自由記述を置換しますか？',parent=win):return
                fields[r+'_profile'].set('');t.delete('1.0','end');t.insert('1.0',data['prompt'])
            except (OSError,ValueError) as exc:messagebox.showerror('キャラクター読込',str(exc),parent=win)
        ttk.Button(f,text='キャラクター読込',command=load_character).pack(anchor='w')
        for key,label in ((role,'自由記述（英語）'),(role+'_extra','追加の特徴・装備・姿勢（英語）')):
            ttk.Label(f,text=label).pack(anchor='w',pady=(12,3))
            t=tk.Text(f,height=6,wrap='word');t.insert('1.0',state.get(key,''));t.pack(fill='x');fields[key]=t
    character_note=tk.StringVar(value='名前付き設定は外見のみ抽選します。単独人物向けの姿勢・背景・装備・画風は引き継ぎません。')
    ttk.Label(chars,textvariable=character_note,wraplength=950).grid(row=1,column=0,columnspan=2,sticky='w',pady=12)
    for i,(key,label) in enumerate(zip(se.AXES,('相互作用','人物配置','背景','照明','画風','カメラ角度'))):
        f=ttk.LabelFrame(scene,text=label,padding=5);f.grid(row=1+i//3,column=i%3,sticky='nsew',padx=4,pady=4);scene.columnconfigure(i%3,weight=1)
        axis_frames[key]=f
        box=tk.Listbox(f,selectmode='multiple',exportselection=False,height=min(10,len(lib[key])));scroll=ttk.Scrollbar(f,command=box.yview);box.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');box.pack(fill='both',expand=True)
        names=list(lib[key]);boxes[key]=(box,names)
        for j,n in enumerate(names):
            box.insert('end',n)
            if n in state.get(key,[]):box.selection_set(j)
        ttk.Button(f,text='全選択',command=lambda b=box:b.selection_set(0,'end')).pack(side='left')
        ttk.Button(f,text='全解除',command=lambda b=box:b.selection_clear(0,'end')).pack(side='left')
    refresh_styles(selected=state['style'])
    camera_frame=ttk.LabelFrame(scene,text='視点・撮影距離',padding=5);camera_frame.grid(row=0,column=0,columnspan=3,sticky='ew',padx=4,pady=4)
    mode_vars={m:tk.BooleanVar(value=m in camera.mode_candidates(state)) for m in camera.MODES}
    distance_vars={}
    for m,label in camera.MODES.items():
        row=ttk.Frame(camera_frame);row.pack(fill='x',pady=2)
        ttk.Checkbutton(row,text=label,variable=mode_vars[m],command=lambda:sync_camera()).pack(side='left')
        pool=camera.distance_candidates(state,m) if m in camera.mode_candidates(state) else ['腰上' if m=='third' else '胸上']
        distance_vars[m]={d:tk.BooleanVar(value=d in pool) for d in camera.DISTANCES[m]}
        for d,v in distance_vars[m].items():
            ttk.Checkbutton(row,text=d,variable=v,command=lambda:sync_camera()).pack(side='left',padx=2)
        ttk.Button(row,text='全選択',command=lambda m=m:select_distances(m,True)).pack(side='left',padx=2)
        ttk.Button(row,text='全解除',command=lambda m=m:select_distances(m,False)).pack(side='left')
    ttk.Label(camera_frame,text='視点を抽選 → 選ばれた視点の撮影距離を抽選。各1候補なら固定。').pack(anchor='w')
    ttk.Label(scene,text='視点・撮影距離・角度などは複数選択でランダム。人物配置は三人称専用。').grid(row=3,column=0,columnspan=3,sticky='w')
    for i,(key,label) in enumerate((('count','生成枚数'),('seed','探索Seed（空欄=ランダム）'),('width','幅'),('height','高さ'),('quality','画質'))):
        ttk.Label(settings,text=label).grid(row=i,column=0,sticky='w',pady=5)
        v=tk.StringVar(value=str(state[key]));fields[key]=v
        widget=ttk.Combobox(settings,textvariable=v,values=('standard',),state='readonly') if key=='quality' else ttk.Entry(settings,textvariable=v)
        if key in ('width','height'):widget.configure(state='readonly')
        widget.grid(row=i,column=1,sticky='ew')
    ttk.Label(settings,text='三人称1536×1024／一人称1024×1536 / 32 Steps / CFG 5.0。接続・モデル・冷却・保存は共通設定。旧画質倍率は使用しません。',wraplength=850).grid(row=7,column=0,columnspan=4,sticky='w')
    ttk.Label(settings,text='追加ネガティブ（英語・任意）').grid(row=8,column=0,sticky='w')
    negative=tk.Text(settings,height=4,width=65,wrap='word');negative.insert('1.0',state.get('negative_extra',''));negative.grid(row=9,column=0,columnspan=4,sticky='ew');fields['negative_extra']=negative
    compare_frame=ttk.LabelFrame(settings,text='第4回 カメラ距離比較（現在の視点・人物設定）',padding=5);compare_frame.grid(row=10,column=0,columnspan=4,sticky='ew',pady=6)
    compare_n=tk.StringVar(value=str(state.get('compare_n',10)));ttk.Label(compare_frame,text='Seed組数').grid(row=0,column=0,sticky='w');ttk.Entry(compare_frame,textvariable=compare_n,width=6).grid(row=0,column=1,sticky='w')
    ttk.Label(compare_frame,text='三人称 S～W：胸上・腰上・膝上・全身・広め全身（各5枚）',wraplength=850).grid(row=1,column=0,columnspan=2,sticky='w')
    ttk.Label(compare_frame,text='一人称 X～Z＋AA：顔アップ・胸上・腰上・全身（各4枚）。視点を選択して開始。',wraplength=850).grid(row=2,column=0,columnspan=2,sticky='w')
    def selected_modes():return [m for m,v in mode_vars.items() if v.get()]
    def selected_distances(mode):return [d for d,v in distance_vars[mode].items() if v.get()]
    def select_distances(mode,all_on):
        for v in distance_vars[mode].values():v.set(all_on)
        sync_camera()
    def sync_camera(*_):
        modes=selected_modes()
        mode=modes[0] if modes else 'third'
        fields['width'].set(str(camera.SIZES[mode][0]));fields['height'].set(str(camera.SIZES[mode][1]))
        if len(modes)>1:
            fields['width'].set('1536 / 1024');fields['height'].set('1024 / 1536')
        if 'third' in modes:
            char_frames['b'].grid();axis_frames['interaction'].grid();axis_frames['composition'].grid()
        else:
            char_frames['b'].grid_remove();axis_frames['interaction'].grid_remove();axis_frames['composition'].grid_remove()
        if 'first' in modes:book.add(single_tab,text='一人称詳細設定')
        else:book.hide(single_tab)
        sync_single()
    def sync_single(*_):
        modes=selected_modes()
        distances=selected_distances('first') if 'first' in modes else []
        if modes==['first'] and distances==['顔アップ']:
            char_frames['a'].grid_remove()
            character_note.set('顔アップでは自由記述・追加特徴・装備・名前付き設定を使用しません。一人称詳細設定で顔を指定してください。元の記述は他の撮影距離のため保持します。')
        else:
            char_frames['a'].grid()
            character_note.set('名前付き設定は外見のみ抽選します。一人称の顔アップでは詳細設定のみ適用します。')
        for group,items in single.GROUPS.items():
            visible=[k for k in items if any(single.visible(k,d) for d in distances)]
            if visible:single_book.add(single_pages[group],text=group)
            else:single_book.hide(single_pages[group])
            for k in items:
                if k in visible:
                    i=visible.index(k);single_frames[k].grid(row=i//2,column=(i%2)*2)
                else:single_frames[k].grid_remove()
    sync_camera()
    preset_data=se.presets()
    preset_var=tk.StringVar(value=preset_data['default'])
    def apply_state(sample):
        old=model.get();model.set(sample.get('model_profile','anime'));model_label.set(model_data[model.get()]['label']);refresh_styles(old,sample['style'])
        modes=camera.mode_candidates(sample)
        for m,var in mode_vars.items():
            var.set(m in modes)
            if m in modes:
                pool=camera.distance_candidates(sample,m)
                for d,v in distance_vars[m].items():v.set(d in pool)
        for k,v in fields.items():
            value=str(sample.get(k,''))
            if isinstance(v,tk.Text):v.delete('1.0','end');v.insert('1.0',value)
            else:v.set(value)
        for k,(box,names) in boxes.items():
            box.selection_clear(0,'end')
            for i,name in enumerate(names):
                if name in sample[k]:box.selection_set(i)
        for k,(enabled,lst,opts) in single_controls.items():
            cfg=sample['single_settings'][k];enabled.set(cfg['enabled'])
            if lst is not None:
                lst.selection_clear(0,'end')
                for j,v in enumerate(opts):
                    if v in cfg['values']:lst.selection_set(j)
        compare_n.set(str(sample.get('compare_n',10)));check_n.set(str(sample.get('check_n',1)));hand_distance.set(sample.get('hand_distance','腰上'))
        sync_camera();sync_single()
    def load_sample():
        try:apply_state(se.sample_state(lib,preset_var.get()))
        except Exception as exc:messagebox.showerror('プリセット',str(exc),parent=win);return
        status.set('プリセットを読み込みました（未保存）: '+preset_var.get())
    preset_bar=ttk.Frame(chars);preset_bar.grid(row=2,column=0,columnspan=2,sticky='w')
    ttk.Label(preset_bar,text='サンプル設定').pack(side='left')
    ttk.Combobox(preset_bar,textvariable=preset_var,values=list(preset_data['presets']),state='readonly',width=32).pack(side='left',padx=4)
    ttk.Button(preset_bar,text='読込',command=load_sample).pack(side='left')
    gallery=gallery_gui.Gallery(images,ROOT,explorer.catalog,explorer.rate,structure_enabled=True,default_kind='scene')
    def collect():
        s={k:(v.get('1.0','end-1c') if isinstance(v,tk.Text) else v.get()) for k,v in fields.items()}
        s['model_profile']=model.get()
        s['count']=int(s['count'])
        for k,(b,names) in boxes.items():s[k]=[names[i] for i in b.curselection()]
        modes=selected_modes()
        if not modes:raise ValueError('視点を1つ以上選択してください')
        pools={m:selected_distances(m) for m in modes}
        s['shot_mode']=modes[0] if len(modes)==1 else modes
        distances=pools[modes[0]]
        s['camera_distance']=(distances[0] if len(distances)==1 else distances) if len(modes)==1 else pools
        s['width'],s['height']=camera.SIZES[modes[0]]
        s['single_settings']={k:{'enabled':v.get(),'values':[opts[i] for i in lst.curselection()] if lst is not None else []} for k,(v,lst,opts) in single_controls.items()}
        se.validate(s,lib);return s
    def collect_named():
        s=collect();s.update(compare_n=int(compare_n.get()),check_n=int(check_n.get()),hand_distance=hand_distance.get())
        if not 1<=s['compare_n']<=100 or not 1<=s['check_n']<=100:raise ValueError('比較Seed組数は1～100')
        return s
    def save():
        try:se.save_state(collect_named());status.set('設定を保存しました')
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
                    if manifest.get('comparison') and plans:
                        output=comparison.report(plans[0]['run_id']);events.put(('report',str(output)))
                else:plans=se.generate(s,stop,progress,gpu,saved,dry=dry)
                done=sum(m.get('status')=='completed' for m in plans)
                events.put(('status',f'計画 {len(plans)}枚' if dry else f'完了 {done}/{len(plans)}枚'))
            except Exception as e:events.put(('status','エラー: '+str(e)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    intro_tab=ttk.Frame(book,padding=10);book.add(intro_tab,text='キャラ紹介絵')
    def launch_intro(s):
        nonlocal worker,stop
        if worker is not None and worker.is_alive():raise ValueError('生成中です')
        stop=threading.Event();status.set('キャラ紹介絵生成中')
        def work():
            try:
                plans=character_intro.generate(s,stop,progress,gpu,saved)
                events.put(('status',f"紹介絵完了 {sum(m.get('status')=='completed' for m in plans)}/{len(plans)}枚"))
            except Exception as e:events.put(('status','紹介絵エラー: '+str(e)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    character_intro_gui.panel(intro_tab,ROOT,launch_intro)
    import prompt_composer_gui
    compose_tab=ttk.Frame(book,padding=8);book.add(compose_tab,text='プロンプト合成')
    snapshot,apply_ai=prompt_composer_gui.panel(compose_tab,ROOT,launch_intro)
    import nl_prompt_gui
    nl_tab=ttk.Frame(book,padding=8);book.add(nl_tab,text='自然言語AI')
    nl_busy=nl_prompt_gui.panel(nl_tab,snapshot,apply_ai,lambda:book.select(compose_tab),lambda:worker is not None and worker.is_alive())
    import lora_dataset_gui
    dataset_tab=ttk.Frame(book,padding=8);book.add(dataset_tab,text='LoRA教師画像')
    def review_training(character):
        import lora_review_gui
        lora_review_gui.open_window(win,ROOT,character)
    lora_dataset_gui.panel(dataset_tab,ROOT,launch_intro,review=review_training)
    def launch_comparison(all_views=False,forced_mode=None,hand=False):
        nonlocal worker,stop
        if worker is not None and worker.is_alive():return
        try:
            s=collect()
            if s['model_profile']!='anime':raise ValueError('従来の比較実験はアニメモデルを選択してください')
            n=int(check_n.get() if all_views or forced_mode else compare_n.get())
            if not (all_views or forced_mode or hand) and len(camera.mode_candidates(s))>1:
                raise ValueError('第4回比較は視点を1つ選択するか全視点一括を使用してください')
            if hand:
                s.update(shot_mode='third',camera_distance=hand_distance.get(),hand_distance=hand_distance.get(),width=1536,height=1024,interaction=['剣戟']);se.validate(s,lib)
            if forced_mode:
                s.update(shot_mode=forced_mode,camera_distance='腰上',width=camera.SIZES[forced_mode][0],height=camera.SIZES[forced_mode][1]);se.validate(s,lib)
            if not 1<=n<=100:raise ValueError('Seed組数は1～100')
            if all_views:
                s.update(shot_mode='third',camera_distance='腰上',width=1536,height=1024)
                se.validate(s,lib)
        except Exception as e:messagebox.showerror('比較設定',str(e),parent=win);return
        stop=threading.Event();status.set(f"比較実験: {n*(6 if hand else sum(len(c) for c in camera.CODES.values()) if all_views else len(camera.CODES[s['shot_mode']]))}枚")
        def work():
            try:
                output=comparison.generate(s,n,stop=stop,on_progress=progress,on_gpu=gpu,on_image_saved=saved,experiment=6 if hand else 5 if all_views else 4)
                events.put(('report',str(output)))
            except Exception as e:events.put(('status','比較エラー: '+str(e)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    def refresh_report():
        nonlocal worker
        if worker is not None and worker.is_alive():return
        def work():
            try:events.put(('report',str(comparison.report(comparison.latest()))))
            except Exception as e:events.put(('status','レポートエラー: '+str(e)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    ttk.Button(compare_frame,text='第4回 比較実験開始',command=launch_comparison).grid(row=4,column=0,sticky='w')
    ttk.Button(compare_frame,text='最新比較レポート更新・開く',command=refresh_report).grid(row=4,column=1,sticky='w')
    check_n=tk.StringVar(value=str(state.get('check_n',1)))
    ttk.Label(compare_frame,text='全視点確認のSeed組数（各9枚）').grid(row=5,column=0,sticky='w',pady=(8,0))
    ttk.Entry(compare_frame,textvariable=check_n,width=6).grid(row=5,column=1,sticky='w',pady=(8,0))
    ttk.Button(compare_frame,text='全視点・撮影距離を一括生成',command=lambda:launch_comparison(True)).grid(row=6,column=0,columnspan=2,sticky='ew')
    ttk.Button(compare_frame,text='三人称一括（5枚/組）',command=lambda:launch_comparison(forced_mode='third')).grid(row=7,column=0,sticky='ew')
    ttk.Button(compare_frame,text='一人称一括（4枚/組）',command=lambda:launch_comparison(forced_mode='first')).grid(row=7,column=1,sticky='ew')
    ttk.Label(compare_frame,text='人物A/Bを設定して開始。通常設定は変更しません。').grid(row=8,column=0,columnspan=2,sticky='w')
    hand_distance=tk.StringVar(value=state.get('hand_distance','腰上'))
    ttk.Label(compare_frame,text='第5回 手・剣比較（上のSeed組数×6枚）').grid(row=9,column=0,sticky='w')
    ttk.Combobox(compare_frame,textvariable=hand_distance,values=('腰上','全身'),state='readonly',width=10).grid(row=9,column=1,sticky='w')
    ttk.Button(compare_frame,text='第5回 AB～AG 比較開始',command=lambda:launch_comparison(hand=True)).grid(row=10,column=0,columnspan=2,sticky='ew')
    study_tab=ttk.Frame(book,padding=12);book.add(study_tab,text='画風厳選')
    study_n=tk.StringVar(value='4');study_seed=tk.StringVar()
    study_modes={'第1回・標準17画風':7,'第2回・改良12画風':8,'予備実験・人数制御6条件':9,'第3回・単独人物12画風':10,'第4回・登録キャラ4画風':11,'第5回・複数キャラ7画風':12,'第6回・T12要素比較8画風':13,'第7回・T12融合削除8画風':14,'姿勢第1回・8姿勢比較':15,'口形状第1回・3条件':16,'姿勢第2回・OpenPose比較':19,'ドット絵アニメ第1回':20}
    study_mode=tk.StringVar(value='ドット絵アニメ第1回');study_control=tk.StringVar(value='C01')
    ttk.Combobox(study_tab,textvariable=study_mode,values=list(study_modes),state='readonly',width=34).pack(anchor='w')
    ttk.Label(study_tab,text='第2回で使用する三人称の人数制御条件（予備実験結果から選択）').pack(anchor='w')
    ttk.Combobox(study_tab,textvariable=study_control,values=[f'C{i:02d}' for i in range(1,7)],state='readonly').pack(anchor='w')
    ttk.Label(study_tab,text='第3回は単独人物・顔アップ／腰上／全身。人数制御条件は第2回のみ適用。通常生成設定は変更しません。').pack(anchor='w')
    study_character=tk.StringVar()
    character_row=ttk.Frame(study_tab);character_row.pack(fill='x')
    ttk.Label(character_row,text='第4回の登録キャラ').pack(side='left')
    character_box=ttk.Combobox(character_row,textvariable=study_character,state='readonly',values=character_library.listing(ROOT))
    character_box.configure(postcommand=lambda:character_box.configure(values=character_library.listing(ROOT)))
    character_box.pack(side='left',fill='x',expand=True)
    def import_study_characters():
        path=filedialog.askopenfilename(parent=win,filetypes=[('JSON','*.json')])
        if not path:return
        try:
            existing=set(character_library.listing(ROOT))
            overwrite=messagebox.askyesnocancel('キャラJSON取込','同名キャラクターがある場合、外見・顔用プロンプトを更新しますか？\nはい：更新／いいえ：既存保持／キャンセル：取込中止',parent=win)
            if overwrite is None:return
            added,skipped=character_library.import_presets(path,ROOT,overwrite=overwrite)
            character_box.configure(values=character_library.listing(ROOT))
            if added:study_character.set(added[0])
            refresh_multi()
            updated=sum(n in existing for n in added)
            messagebox.showinfo('登録',f'追加: {len(added)-updated} / 更新: {updated} / 既存保持: {len(skipped)}',parent=win)
        except (OSError,ValueError,KeyError) as e:messagebox.showerror('登録',str(e),parent=win)
    ttk.Button(character_row,text='キャラJSON取込',command=import_study_characters).pack(side='left')
    multi=ttk.Frame(study_tab);multi.pack(fill='x')
    ttk.Label(multi,text='第5～7回・姿勢実験対象キャラ（複数選択）').pack(anchor='w')
    multi_box=tk.Listbox(multi,selectmode='extended',exportselection=False,height=6)
    multi_box.pack(fill='x')
    def refresh_multi():
        old={multi_box.get(i) for i in multi_box.curselection()}
        multi_box.delete(0,'end')
        for i,name in enumerate(character_library.listing(ROOT)):
            multi_box.insert('end',name)
            if name in old or not old:multi_box.selection_set(i)
    refresh_multi()
    ttk.Button(multi,text='一覧更新',command=refresh_multi).pack(side='left')
    ttk.Button(multi,text='全選択',command=lambda:multi_box.selection_set(0,'end')).pack(side='left')
    ttk.Button(multi,text='全解除',command=lambda:multi_box.selection_clear(0,'end')).pack(side='left')
    manager_tab=ttk.Frame(book,padding=8);book.add(manager_tab,text='キャラクター管理')
    character_manager_gui.panel(manager_tab,ROOT,on_change=refresh_multi)
    study_fields=ttk.Frame(study_tab);study_fields.pack(anchor='w',pady=6)
    ttk.Label(study_fields,text='Seed組数（1～10）').pack(side='left');ttk.Entry(study_fields,textvariable=study_n,width=5).pack(side='left')
    ttk.Label(study_fields,text='探索Seed（空欄=ランダム）').pack(side='left',padx=6);ttk.Entry(study_fields,textvariable=study_seed,width=22).pack(side='left')
    def start_study():
        nonlocal worker,stop
        if worker is not None and worker.is_alive():return
        try:
            n=int(study_n.get());seed=study_seed.get().strip()
            if not 1<=n<=10:raise ValueError('Seed組数は1～10')
            if seed:int(seed)
        except ValueError as e:messagebox.showerror('画風厳選',str(e),parent=win);return
        experiment=study_modes[study_mode.get()];control_id=study_control.get()
        character_name=study_character.get()
        if experiment==11 and character_name not in character_library.listing(ROOT):
            messagebox.showerror('画風厳選','登録キャラクターを選択してください',parent=win);return
        character_names=[multi_box.get(i) for i in multi_box.curselection()]
        if experiment==20:
            character_names=['Jessica v2']
            if character_names[0] not in character_library.listing(ROOT):
                messagebox.showerror('ドット絵実験','Jessica v2 を登録してください',parent=win);return
        if experiment in (12,13,14,15,16,19,20) and not character_names:
            messagebox.showerror('画風厳選','対象キャラを選択してください',parent=win);return
        count=n*((5 if experiment==20 else 12 if experiment==19 else 3 if experiment==16 else 8 if experiment==15 else 16 if experiment in (13,14) else 14)*len(character_names) if experiment in (12,13,14,15,16,19,20) else {7:51,8:36,9:12,10:36,11:8}[experiment])
        if experiment in (12,13,14,15,16,19,20) and not messagebox.askyesno('画風厳選',(f'{count}枚を生成しますか？' if experiment in (16,19) else f'{len(character_names)}人 × 8姿勢 × {n} Seed = {count}枚を生成しますか？' if experiment==15 else f'{len(character_names)}人 × {8 if experiment in (13,14) else 7}画風 × 2構図 × {n} Seed = {count}枚を生成しますか？'),parent=win):return
        stop=threading.Event();status.set(f'画風厳選: {count}枚')
        def work():
            try:
                output,run=scene_style_study.generate(n,seed,stop,progress,gpu,saved,experiment=experiment,control_id=control_id,character_name=character_name,character_names=character_names)
                events.put(('study_report',(str(output),run)))
            except Exception as exc:events.put(('status','画風厳選エラー: '+str(exc)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    def study_review():
        try:run=comparison.latest(experiment=study_modes[study_mode.get()])
        except ValueError as exc:messagebox.showerror('画風厳選',str(exc),parent=win);return
        gallery.kind.set('scene');gallery.rating.set('all');gallery.style.set('all');gallery.order.set('random')
        gallery.blind_review=study_modes[study_mode.get()] in (12,13,14,15,16,19,20)
        gallery.query.set(run);gallery.shuffle_review();gallery.refresh();book.select(images);gallery.canvas.focus_set()
    def study_report():
        nonlocal worker
        if worker is not None and worker.is_alive():return
        experiment=study_modes[study_mode.get()]
        def work():
            try:
                run=comparison.latest(experiment=experiment);output=comparison.report(run)
                if experiment==20:
                    import pixel_study
                    pixel_study.export(run)
                events.put(('report',str(output)))
            except Exception as exc:events.put(('status','レポートエラー: '+str(exc)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    ttk.Label(study_tab,text='ドット絵第1回：Jessica v2固定、5姿勢×Seed。生成後pixelフォルダに4条件のシート/GIF。採点後レポート更新で再選択・再変換。',wraplength=750).pack(anchor='w')
    ttk.Label(study_tab,text='姿勢第2回：Y08固定・4姿勢 × 3条件（なし / 0.65 / 1.0）。骨格画像は自動作成。',wraplength=750).pack(anchor='w')
    ttk.Button(study_tab,text='画風比較画像を生成',command=start_study).pack(anchor='w',pady=6)
    ttk.Button(study_tab,text='最新の画風比較を評価（数字キー1～5）',command=study_review).pack(anchor='w',pady=6)
    ttk.Button(study_tab,text='最新の画風比較レポートを更新・開く',command=study_report).pack(anchor='w',pady=6)
    ttk.Label(study_tab,text='好みだけを1～5で評価。report.jsonとgroup_*.jpgを共有すると、画像の忠実性や破綻を別途分析できます。',wraplength=750).pack(anchor='w')
    # Keep the named scene controls accessible even when the character tab is hidden.
    profile_bar=ttk.Frame(bar);profile_bar.grid(row=2,column=0,columnspan=4,sticky='ew',padx=2,pady=3)
    profile_bar.columnconfigure(1,weight=1)
    ttk.Label(profile_bar,text='シーン設定名').grid(row=0,column=0,sticky='w')
    profile_name=tk.StringVar()
    profile_box=ttk.Combobox(profile_bar,textvariable=profile_name,values=scene_profiles.listing())
    profile_box.grid(row=0,column=1,sticky='ew',padx=4)
    def save_named():
        try:
            name=profile_name.get().strip();s=collect_named()
            if scene_profiles.path_for(name).exists():
                if not messagebox.askyesno('上書き','同名のシーン設定を上書きしますか？',parent=win):return
            scene_profiles.save(name,s,lib)
            profile_name.set(name);profile_box.configure(values=scene_profiles.listing());status.set('名前付き設定を保存: '+name)
        except Exception as exc:messagebox.showerror('名前付き設定',str(exc),parent=win)
    def load_named():
        try:
            name=profile_name.get().strip();sample,changes=scene_profiles.load(name,lib)
            apply_state(sample)
            status.set('名前付き設定を読込: '+name+' / 復旧 '+str(len(changes))+'件')
            if changes:
                d=tk.Toplevel(win);d.title('設定の自動復旧');d.geometry('650x420')
                t=tk.Text(d,wrap='word');t.pack(fill='both',expand=True)
                t.insert('1.0','現在の定義に合わせて復旧しました。保存元は変更していません。\n\n'+'\n'.join(changes));t.configure(state='disabled')
        except Exception as exc:messagebox.showerror('名前付き設定',str(exc),parent=win)
    ttk.Button(profile_bar,text='名前付き保存',command=save_named).grid(row=0,column=2,padx=2)
    ttk.Button(profile_bar,text='読込',command=load_named).grid(row=0,column=3,padx=2)
    for i,(label,fn) in enumerate((('ランダム生成',launch),('途中終了',lambda:stop.set() if stop else None),('生成再開',lambda:launch(resuming=True)),('Dry-run',lambda:launch(True)),('プロンプト確認',preview),('設定保存',save),('操作ロック',lock.lock))):
        ttk.Button(bar,text=label,command=fn).grid(row=i//4,column=i%4,sticky='ew',padx=2,pady=2)
    def poll():
        try:
            while True:
                kind,data=events.get_nowait()
                if kind=='image':
                    gallery.add_saved(*data);temp_update(data[1])
                elif kind=='study_report':
                    output,run=data;status.set('画風比較レポート: '+output)
                    if not lock.locked:
                        try:os.startfile(output)
                        except OSError:pass
                elif kind=='report':
                    status.set('比較レポート: '+data)
                    if not lock.locked:
                        try:os.startfile(data)
                        except OSError:pass
                else:status.set(data)
        except queue.Empty:pass
        gallery.flush_updates(not lock.locked and book.select()==str(images));win.after(200,poll)
    def close():
        if lock.locked:return
        if stop:stop.set()
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);win.after(200,poll);win.mainloop()
    if worker is not None and worker.is_alive():worker.join()
