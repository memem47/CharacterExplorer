"""CharacterExplorer v0.8.1.4.39 settings and gallery UI; standard library only."""
import copy, json, math, queue, threading, traceback, shutil, datetime, os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import explorer as ex
import pose_choice_gui
import anatomy_gui
import assets_gui
import quality
import gpu_cooling
import band_gui
import bands
import resume
import profiles
import pixel_gui
import gallery_gui
import ui_lock
import character_manager_gui
import app_startup
import temp_settings_gui
import selector_repair
import gui_session
import details_gui
from power import prevent_sleep
from paths import workflow_path
ROOT=ex.ROOT


def validate(c,lib,w):
    ex.old.assert_nodes(w)
    quality.effective(c,w)
    gpu_cooling.settings(c.get('gpu_cooling'))
    ex.old.keep_comfy_output(c)
    ex.old.temp_cleanup.policy(c)
    a=ex.parser().parse_args([])
    d=ex.domains(a,c,lib)
    if not 1<=c['count']<=10000: raise ValueError('枚数は1～10000')
    if not c['server'].startswith(('http://','https://')): raise ValueError('API URLが不正です')
    if c['timeout_seconds']<=0: raise ValueError('タイムアウトは正数')
    if not d['cfg'] or any(not math.isfinite(x) or not 0<=x<=100 for x in d['cfg']): raise ValueError('CFGが不正です')
    if not d['steps'] or any(type(x)!=int or not 1<=x<=10000 for x in d['steps']): raise ValueError('Stepsが不正です')
    ex.validate_definitions(lib)
    for k in ('width','height'):
        n=w['11']['inputs'][k]
        if type(n)!=int or n<64 or n>8192 or n%8: raise ValueError('解像度は64～8192、8の倍数')
    den=w['14']['inputs']['denoise']
    if not 0<=den<=1: raise ValueError('Denoiseは0～1')
    g={k:v[0] for k,v in d.items()};kind,style=ex.assets.selection(c)
    if kind=='character':ex.construct_prompt(g,lib,kind,style,full_body=c.get('full_body',False),portrait_preview=quality.selected(c)=='portrait_preview')
    else:ex.assets.prompt(g,lib,kind,style)
    return d


def gui():
    win=tk.Tk();win.title('CharacterExplorer v0.8.1.4.39')
    if not app_startup.authenticate(win):return
    try:
        c,lib=ex.load(); c,repairs=selector_repair.reconcile(c,lib); w=ex.old.load_json(workflow_path(ROOT,c['workflow'])); validate(c,lib,w)
        if not app_startup.prepare(win,c['server']):win.destroy();return
        c=ex.old.temp_cleanup.resolved(c,ROOT)
    except Exception as exc:
        messagebox.showerror('起動エラー',str(exc),parent=win);win.destroy();return
    saved_lib=copy.deepcopy(lib)
    win.geometry('1150x850');win.minsize(850,650);win.deiconify()
    access_lock=ui_lock.Lock(win)
    status=tk.StringVar(value='準備完了'); events=queue.Queue(); running=False; stop_event=None; worker=None; image_ref=None; items=[]
    # Reserve the footer before the expanding notebook can claim the window.
    footer=ttk.Frame(win,padding=(8,4));footer.pack(side='bottom',fill='x')
    status_label=ttk.Label(footer,textvariable=status,wraplength=800);status_label.pack(side='bottom',fill='x',pady=3)
    footer.bind('<Configure>',lambda e:status_label.configure(wraplength=max(200,e.width-16)))
    temp_update=temp_settings_gui.counter(footer)
    bottom=ttk.Frame(footer);bottom.pack(fill='x')
    profile_bar=ttk.Frame(win,padding=(8,4));profile_bar.pack(fill='x')
    profile_var=tk.StringVar();active_profile=[None];loaded_profile=[None]
    ttk.Label(profile_bar,text='名前付き設定').pack(side='left')
    profile_combo=ttk.Combobox(profile_bar,textvariable=profile_var,values=profiles.listing(),width=28);profile_combo.pack(side='left',padx=4)
    profile_status=tk.StringVar(value='未選択（従来の保存方式）');ttk.Label(profile_bar,textvariable=profile_status).pack(side='left',padx=5)
    book=ttk.Notebook(win);book.pack(fill='both',expand=True,padx=8,pady=8)
    tabs={}
    for k,label in [('basic','基本・探索'),('assets','生成対象・画風'),('genes','外見設定'),('body','体型詳細'),('clothing','衣装・装備'),('background','背景'),('scene','シーン・演出'),('injury','エフェクト'),('details','仕上げ・ディテール'),('pose','姿勢・プリセット'),('anatomy','機械化・身体構造'),('workflow','生成モデル・画質'),('json','プロンプト・詳細JSON'),('gallery','画像・評価')]:
        f=ttk.Frame(book,padding=10);book.add(f,text=label);tabs[k]=f
    fields={}; choices={}; modes={}; nums={}; dirty={}; json_paths={}; editors={}; loaded_text={}
    def entry(parent,key,label,value,row,col=0,width=30):
        ttk.Label(parent,text=label).grid(row=row,column=col,sticky='w',padx=5,pady=5)
        v=tk.StringVar(value=str(value)); fields[key]=v; ttk.Entry(parent,textvariable=v,width=width).grid(row=row,column=col+1,sticky='ew',padx=5,pady=5);return v
    basic=tabs['basic'];basic.columnconfigure(1,weight=1)
    entry(basic,'count','生成枚数',c['count'],0);entry(basic,'search_seed','探索Seed（空欄=毎回ランダム）',c.get('search_seed') if c.get('search_seed') is not None else '',1)
    entry(basic,'server','ComfyUI API URL',c['server'],2);entry(basic,'timeout','1枚の待機上限（秒）',c['timeout_seconds'],3)
    entry(basic,'min_rating','親の最低評価（1～5）',c.get('gui_min_rating',4),4);entry(basic,'mutation','突然変異率（0～1）',c.get('gui_mutation',.25),5)
    duplicates=tk.BooleanVar(value=c.get('avoid_duplicates',True));ttk.Checkbutton(basic,text='同一API条件の重複を回避',variable=duplicates).grid(row=6,column=0,columnspan=1,sticky='w',pady=5)
    full_body=tk.BooleanVar(value=c.get('full_body',False))
    ttk.Checkbutton(basic,text='全身画像（頭から足先まで画面内に収める）',variable=full_body).grid(row=6,column=1,sticky='e',padx=5,pady=5)
    prevent_idle_sleep=tk.BooleanVar(value=c.get('prevent_idle_sleep',True))
    ttk.Checkbutton(basic,text='生成中はPCの自動スリープを抑止（画面消灯は許可）',variable=prevent_idle_sleep).grid(row=12,column=0,columnspan=2,sticky='w',pady=3)
    anatomy_ref=[None]
    def sync_mechanical(*_):
        enabled=not anatomy_ref[0].enabled.get() if anatomy_ref[0] is not None else not c['anatomy']['enabled']
        panel=nums.get('mechanical')
        if panel is not None:
            panel.set_enabled(enabled)
            panel.frame.configure(text='機械度（全身）' if enabled else '機械度（部位別ONのため非適用）')
    def build_bands():
        for panel in nums.values():panel.frame.destroy()
        nums.clear()
        clothing_mode.set(ex.clothing.mode(c))
        for i,(k,label) in enumerate([('mechanical','機械度'),('gender','性別表現'),('exposure','露出度'),('gearquality','装備品質')]):
            parent=basic if i<2 else clothing_bands
            frame=ttk.LabelFrame(parent,text=label,padding=4);frame.grid(row=7 if i<2 else 0,column=i%2,sticky='nsew',padx=3,pady=3)
            panel=band_gui.Panel(frame,c[k],lib[k],height=5 if k=='mechanical' else 3,minimum=bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0);panel.frame=frame;nums[k]=panel
        sync_mechanical();sync_clothing()

    ttk.Label(basic,text='random=選択段階から均等抽選、fixed=1段階固定。',wraplength=850).grid(row=11,column=0,columnspan=2,sticky='w')
    def scroll_body(parent):
        canvas=tk.Canvas(parent,highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(parent,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y');canvas.configure(yscrollcommand=scroll.set)
        body=ttk.Frame(canvas);wid=canvas.create_window((0,0),window=body,anchor='nw')
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width))
        return body
    genes=scroll_body(tabs['genes'])
    clothing_mode=tk.StringVar(value=ex.clothing.mode(c))
    clothing_bar=ttk.Frame(tabs['clothing']);clothing_bar.pack(fill='x',pady=(0,6))
    for value,label in ex.clothing.MODES.items():ttk.Radiobutton(clothing_bar,text=label,variable=clothing_mode,value=value).pack(side='left',padx=6)
    clothing_hint=tk.StringVar();ttk.Label(tabs['clothing'],textvariable=clothing_hint,wraplength=850).pack(fill='x')
    clothing_content=scroll_body(tabs['clothing'])
    clothing_bands=ttk.Frame(clothing_content);clothing_bands.pack(fill='x');clothing_bands.columnconfigure(0,weight=1);clothing_bands.columnconfigure(1,weight=1)
    clothing=ttk.Frame(clothing_content);clothing.pack(fill='both',expand=True)
    background=scroll_body(tabs['background'])
    scene=scroll_body(tabs['scene'])
    injury=scroll_body(tabs['injury'])
    gene_frames={}
    def sync_clothing(*_):
        simple=clothing_mode.get()=='simple'
        clothing_hint.set('露出度・装備品質・衣装色・材質を使用' if simple else '衣装種類・装備品質・衣装色・材質を使用')
        if 'exposure' in nums:
            if simple:nums['exposure'].frame.grid()
            else:nums['exposure'].frame.grid_remove()
        if 'outfit' in gene_frames:
            if simple:gene_frames['outfit'].grid_remove()
            else:gene_frames['outfit'].grid()
    clothing_mode.trace_add('write',sync_clothing)
    preset_bar=ttk.Frame(tabs['body']);preset_bar.pack(fill='x',pady=(0,6))
    ttk.Label(preset_bar,text='基本体型プリセット').pack(side='left')
    preset_var=tk.StringVar(value='指定なし')
    preset_combo=ttk.Combobox(preset_bar,textvariable=preset_var,state='readonly',width=18);preset_combo.pack(side='left',padx=5)
    def apply_body_preset():
        try:
            values=ex.body_genes.preset_values(lib,preset_var.get())
            for k,v in values.items():
                box,keys=choices[k];modes[k].set('fixed');box.selection_clear(0,'end');box.selection_set(keys.index(v));box.see(keys.index(v))
        except (KeyError,ValueError) as exc:messagebox.showerror('体型プリセット',str(exc))
    ttk.Button(preset_bar,text='部位設定へ適用',command=apply_body_preset).pack(side='left')
    ttk.Label(preset_bar,text='適用後は各部位を自由に変更できます').pack(side='left',padx=5)
    body=scroll_body(tabs['body'])
    asset_body=scroll_body(tabs['assets'])
    asset_settings=ttk.Frame(asset_body);asset_settings.pack(fill='x')
    render_settings=ttk.Frame(asset_body);render_settings.pack(fill='both',expand=True)
    for parent in (genes,clothing,background,scene,injury,body,render_settings):
        parent.columnconfigure(0,weight=1);parent.columnconfigure(1,weight=1)
    clothing_keys=('color','material','outfit','equipment')
    gene_groups=((genes,tuple(k for k in ex.CATEGORIES if k not in (*clothing_keys,'background','injury','effect','pose','scene'))),(clothing,clothing_keys),(background,('background',)),(scene,('scene',)),(injury,('injury','effect')),(body,ex.body_genes.KEYS),(render_settings,('render_style',)))
    labels={'color':'衣装色','material':'材質','pose':'ポーズ','face':'表情','hairstyle':'髪型','haircolor':'髪色','skincolor':'肌色','eyecolor':'目色','bodytype':'体形','outfit':'衣装種類','age':'年齢（成人）','head_ratio':'頭身（4頭身画風では非適用）','injury':'外傷（非グラフィック）','render_style':'描画タッチ（ドット絵画風では非適用）'}
    labels.update(ex.body_genes.LABELS)
    labels.update(background='背景・ロケーション',equipment='携行装備（衣装と色・材質・品質を共有）',effect='ゲームエフェクト',scene='画像の用途・場面・雰囲気')
    def build_genes():
        preset_combo.configure(values=list(lib[ex.body_genes.PRESET]))
        if preset_var.get() not in lib[ex.body_genes.PRESET]:preset_var.set(next(iter(lib[ex.body_genes.PRESET])))
        for parent,keys in gene_groups:
            for child in parent.winfo_children():child.destroy()
        choices.clear();modes.clear();gene_frames.clear()
        for parent,keys in gene_groups:
          for i,k in enumerate(keys):
            f=ttk.LabelFrame(parent,text=labels[k],padding=5);f.grid(row=i//2,column=i%2,columnspan=2 if k in ('render_style','background','scene') else 1,sticky='nsew',padx=4,pady=4);parent.rowconfigure(i//2,weight=1)
            gene_frames[k]=f
            s=c.get(k,{'mode':'fixed','value':ex.scene_genes.DEFAULTS.get(k,ex.body_genes.DEFAULT if k in ex.body_genes.KEYS else '従来の画風')});mode=tk.StringVar(value=s['mode']);modes[k]=mode;ttk.Combobox(f,textvariable=mode,values=['random','fixed','all'] if k=='render_style' else ['random','fixed'],state='readonly',width=10).pack(anchor='w')
            if k=='render_style':ttk.Label(f,text='all: 周回内は同条件、周回ごとに再抽選').pack(anchor='w')
            panel=ttk.Frame(f);panel.pack(fill='both',expand=True);box=tk.Listbox(panel,selectmode='multiple',exportselection=False,height=12 if k=='effect' else 19 if k=='scene' else 14 if k=='background' else 9 if k=='render_style' else 5 if k in clothing_keys or k in ex.body_genes.KEYS else 3);box.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(panel,command=box.yview);scroll.pack(side='right',fill='y');box.config(yscrollcommand=scroll.set)
            allowed=[s['value']] if s['mode']=='fixed' else s['candidates'];keys=ex.clothing.outfit_names(lib) if k=='outfit' else list(lib[k]);choices[k]=(box,keys)
            for j,key in enumerate(keys):
                box.insert('end',key+' | '+', '.join(lib[k][key].get('positive_add',[])))
                if key in allowed:box.selection_set(j)
            b=ttk.Frame(f);b.pack(fill='x');ttk.Button(b,text='全選択',command=lambda x=box,m=mode:(m.set('random'),x.selection_set(0,'end'))).pack(side='left');ttk.Button(b,text='全解除',command=lambda x=box:x.selection_clear(0,'end')).pack(side='left')
        sync_clothing()
    build_bands();build_genes()
    detail_panel=details_gui.Panel(tabs['details'],c,lib)
    pose_panel=pose_choice_gui.Panel(tabs['pose'],ROOT,c,lib)
    anatomy_panel=anatomy_gui.Panel(tabs['anatomy'],c,lib['anatomy'])
    anatomy_ref[0]=anatomy_panel
    anatomy_panel.enabled.trace_add('write',sync_mechanical)
    sync_mechanical()
    asset_panel=assets_gui.Panel(asset_settings,c,lib)
    wf=tabs['workflow'];wf.columnconfigure(1,weight=1)
    entry(wf,'checkpoint','Checkpointファイル名',w['17']['inputs']['ckpt_name'],0)
    for i,k in enumerate(['width','height'],1):entry(wf,k,k,w['11']['inputs'][k],i)
    for i,k in enumerate(['sampler_name','scheduler','denoise'],3):entry(wf,k,k,w['14']['inputs'][k],i)
    entry(wf,'cfg','CFG候補（カンマ区切り）',','.join(map(str,c['cfg'])),6);entry(wf,'steps','Steps候補（カンマ区切り）',','.join(map(str,c['steps'])),7)
    ttk.Label(wf,text='モデル名・Sampler・SchedulerはComfyUI側で利用可能な値を指定してください。Batch sizeは1固定。',wraplength=850).grid(row=8,column=0,columnspan=2,sticky='w')
    ttk.Label(wf,text='画質（生成ごとに固定）').grid(row=9,column=0,sticky='w',padx=5,pady=5)
    quality_var=tk.StringVar(value=quality.LABELS[quality.selected(c)])
    ttk.Combobox(wf,textvariable=quality_var,values=list(quality.LABELS.values()),state='readonly').grid(row=9,column=1,sticky='ew',padx=5)
    ttk.Label(wf,text='高速・画風確認：512×512 / 12 Steps（初期値）、顔・肩中心。全身指定より優先。通常設定は保持。装備単体・ドット絵は非対応。高・最高品質は単段生成です。',wraplength=850).grid(row=10,column=0,columnspan=2,sticky='w')
    output_frame=ttk.LabelFrame(wf,text='画像の保存先',padding=5);output_frame.grid(row=11,column=0,columnspan=2,sticky='ew',pady=5)
    save_comfy_output=tk.BooleanVar(value=ex.old.keep_comfy_output(c))
    ttk.Radiobutton(output_frame,text='CharacterExplorer側のみ永続保存（ComfyUIは一時画像）',variable=save_comfy_output,value=False).pack(anchor='w')
    ttk.Radiobutton(output_frame,text='ComfyUI側にも保存（二重保存）',variable=save_comfy_output,value=True).pack(anchor='w')
    delete_temp=tk.BooleanVar(value=True);temp_dir=tk.StringVar()
    ttk.Checkbutton(output_frame,text='保存成功後にComfyUIの一時画像を削除',variable=delete_temp).pack(anchor='w')
    temp_row=ttk.Frame(output_frame);temp_row.pack(fill='x')
    ttk.Label(temp_row,text='ComfyUI tempフォルダ').pack(side='left')
    ttk.Entry(temp_row,textvariable=temp_dir).pack(side='left',fill='x',expand=True,padx=4)
    def choose_temp():
        from tkinter import filedialog
        selected=filedialog.askdirectory(parent=win,initialdir=temp_dir.get() or None)
        if selected:temp_dir.set(selected)
    ttk.Button(temp_row,text='参照',command=choose_temp).pack(side='left')
    ttk.Label(output_frame,text='ローカルComfyUI専用。フォルダ未指定時は削除しません。新規計画に適用。',wraplength=700).pack(anchor='w')
    gpu_frame=ttk.LabelFrame(wf,text='GPU自動冷却・温度記録',padding=5);gpu_frame.grid(row=12,column=0,columnspan=2,sticky='ew',pady=5)
    gpu_vars={}
    def set_gpu(config):
        save_comfy_output.set(ex.old.keep_comfy_output(config))
        cleanup=ex.old.temp_cleanup.policy(config);delete_temp.set(cleanup['enabled']);temp_dir.set(cleanup['directory'])
        s=gpu_cooling.settings(config.get('gpu_cooling'))
        for k,v in gpu_vars.items():v.set(s[k])
    gpu_vars['enabled']=tk.BooleanVar();ttk.Checkbutton(gpu_frame,text='GPU自動冷却・ログを有効にする',variable=gpu_vars['enabled']).grid(row=0,column=0,columnspan=4,sticky='w')
    for i,(k,label) in enumerate([('gpu_index','GPU番号'),('high_c','冷却開始 ℃'),('resume_c','生成再開 ℃'),('interval_seconds','計測間隔 秒'),('rest_seconds','生成間休憩 秒'),('max_wait_seconds','最大冷却待機 秒')]):
        v=tk.StringVar();gpu_vars[k]=v;row=1+i//2;col=2*(i%2);ttk.Label(gpu_frame,text=label).grid(row=row,column=col,sticky='w',padx=3);ttk.Entry(gpu_frame,textvariable=v,width=8).grid(row=row,column=col+1,sticky='w',padx=3)
    ttk.Label(gpu_frame,text='ローカルNVIDIA GPU専用。生成中の温度上限は保証しません。計測失敗時は次の送信を停止。',wraplength=600).grid(row=4,column=0,columnspan=4,sticky='w')
    set_gpu(c)
    def get_gpu():
        return gpu_cooling.settings({k:v.get() if k=='enabled' else int(v.get()) for k,v in gpu_vars.items()})
    def collect():
        cc=asset_panel.get(copy.deepcopy(c));ww=copy.deepcopy(w);cc=pose_panel.get(cc);cc['anatomy']=anatomy_panel.get();cc['quality']=next(k for k,v in quality.LABELS.items() if v==quality_var.get())
        for k in ('count','timeout_seconds'):cc[k]=int(fields['timeout' if k=='timeout_seconds' else k].get())
        cc['gui_min_rating']=int(fields['min_rating'].get());cc['gui_mutation']=float(fields['mutation'].get())
        if not 1<=cc['gui_min_rating']<=5 or not 0<=cc['gui_mutation']<=1:raise ValueError('評価1～5、変異率0～1')
        cc['server']=fields['server'].get().strip();text=fields['search_seed'].get().strip();cc['search_seed']=int(text) if text else None;cc['avoid_duplicates']=duplicates.get();cc['full_body']=full_body.get();cc['prevent_idle_sleep']=prevent_idle_sleep.get()
        cc['clothing_mode']=clothing_mode.get()
        for k,panel in nums.items():
            if (k=='mechanical' and cc['anatomy']['enabled']) or (k=='exposure' and cc['clothing_mode']=='detailed'):
                # Preserve the inactive selection for later switching back.
                try:cc[k]=panel.get()
                except ValueError:pass
            else:cc[k]=panel.get()
        for k,(box,keys) in choices.items():
            selected=[keys[i] for i in box.curselection()];mode=modes[k].get()
            if not selected or (mode=='fixed' and len(selected)!=1):
                if k=='outfit' and cc['clothing_mode']=='simple':continue
                raise ValueError(labels[k]+': fixedは1候補、randomは1候補以上を選択')
            cc[k]={'mode':'fixed','value':selected[0]} if mode=='fixed' else {'mode':mode,'candidates':selected}
        cc['details']=detail_panel.get();cc['gpu_cooling']=get_gpu();cc['save_comfy_output']=save_comfy_output.get();cc['delete_comfy_temp']=delete_temp.get();cc['comfy_temp_dir']=temp_dir.get().strip()
        cc['cfg']=[float(x.strip()) for x in fields['cfg'].get().split(',')];cc['steps']=[int(x.strip()) for x in fields['steps'].get().split(',')]
        ww['17']['inputs']['ckpt_name']=fields['checkpoint'].get().strip()
        for k in ('width','height'):ww['11']['inputs'][k]=int(fields[k].get())
        for k in ('sampler_name','scheduler'):ww['14']['inputs'][k]=fields[k].get().strip()
        ww['14']['inputs']['denoise']=float(fields['denoise'].get());ww['11']['inputs']['batch_size']=1
        cc.pop('expression',None);cc.pop('refinement_presets',None);cc.pop('body_preset',None);cc.pop('bodytype',None)
        validate(cc,lib,ww);return cc,copy.deepcopy(lib),ww
    def backup_save(path,data):
        if path.exists():
            stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f');target=ROOT/'settings_backups'/stamp/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
        temp=path.with_name(path.name+'.tmp');ex.old.save_json(temp,data);os.replace(temp,path)
    def save_settings():
        if active_profile[0]:return save_profile()
        try:
            if text.get('1.0','end-1c')!=original[0]:raise ValueError('JSONタブの未適用編集を先に適用してください')
            cc,ll,ww=collect();backup_save(ROOT/'config.json',cc);backup_save(workflow_path(ROOT,cc['workflow']),ww)
            for k,data in ex.settings.changed_prompts(ll,saved_lib).items():
                path=ROOT/'prompts'/f'{k}.json'
                if ex.settings.prompt_definition(ROOT,k)!=saved_lib[k]:raise ValueError('外部変更あり。再読み込みしてください: '+k)
                backup_save(path,data);saved_lib[k]=copy.deepcopy(data)
            show_source()
            status.set('設定保存済み（バックアップあり）')
        except Exception as e:messagebox.showerror('設定エラー',str(e))
    # Prompt definitions are editable directly, including all add/remove/replace rules.
    jf=tabs['json'];jf.rowconfigure(2,weight=1);jf.columnconfigure(0,weight=1)
    filevar=tk.StringVar(value='base');ttk.Label(jf,text='JSON定義を編集。適用でメモリに反映、保存でファイルにも反映。').grid(row=0,column=0,sticky='w')
    chooser=ttk.Combobox(jf,textvariable=filevar,values=list(lib)+['workflow_raw','config_raw'],state='readonly');chooser.grid(row=1,column=0,sticky='ew')
    text=tk.Text(jf,wrap='none',undo=True);text.grid(row=2,column=0,sticky='nsew');vs=ttk.Scrollbar(jf,command=text.yview);vs.grid(row=2,column=1,sticky='ns');text.config(yscrollcommand=vs.set);hs=ttk.Scrollbar(jf,orient='horizontal',command=text.xview);hs.grid(row=3,column=0,sticky='ew');text.config(xscrollcommand=hs.set)
    active=['base'];original=['']
    source_var=tk.StringVar()
    ttk.Label(jf,textvariable=source_var).grid(row=0,column=1,sticky='e')
    def show_source():
        k=active[0]
        if k not in lib:source_var.set('PROFILE / '+active_profile[0] if active_profile[0] else 'LOCAL');return
        path=ex.settings.prompt_path(ROOT,k)
        source_var.set((('DEFAULT + LOCAL' if k=='safety' else 'LOCAL') if path.is_relative_to(ROOT) else 'DEFAULT')+(' / 未保存' if lib[k]!=saved_lib[k] else ''))
    def render_json():
        k=active[0];data=lib[k] if k in lib else (collect()[2] if k=='workflow_raw' else collect()[0]);s=json.dumps(data,ensure_ascii=False,indent=2);text.delete('1.0','end');text.insert('1.0',s);original[0]=s;show_source()
    def switch(event=None):
        if text.get('1.0','end-1c')!=original[0] and not messagebox.askyesno('未適用の編集','編集を破棄して切り替えますか？'):
            filevar.set(active[0]);return
        prev=active[0];active[0]=filevar.get()
        try:render_json()
        except Exception as e:active[0]=prev;filevar.set(prev);messagebox.showerror('設定エラー',str(e))
    def apply_json(save=False):
        nonlocal c,w,lib
        try:
            k=active[0];obj=json.loads(text.get('1.0','end-1c'));cc,ll,ww=collect()
            if k in lib:
                if k=='safety':obj=ex.settings.safety_definition(ex.settings.read(ex.settings.REPO/'defaults/prompts/safety.json'),obj)
                if k=='mechanical':obj=bands.upgrade_mechanical(obj,ex.settings.read(ex.settings.REPO/'defaults/prompts/mechanical.json'))
                ll[k]=obj;ex.validate_definitions(ll);cc,changes=selector_repair.reconcile(cc,ll);validate(cc,ll,ww);lib=ll;c=cc;detail_panel.set(c,lib);build_genes();build_bands();pose_panel.set(c,lib);anatomy_panel.set(c['anatomy'],lib['anatomy']);asset_panel.set(c,lib);path=ROOT/'prompts'/f'{k}.json'
            elif k=='workflow_raw':
                validate(cc,ll,obj);w=obj;path=workflow_path(ROOT,cc['workflow']);fields['checkpoint'].set(w['17']['inputs']['ckpt_name'])
                for q in ('width','height'):fields[q].set(str(w['11']['inputs'][q]))
                for q in ('sampler_name','scheduler','denoise'):fields[q].set(str(w['14']['inputs'][q]))
            else:
                if obj.get('workflow')!=cc['workflow']:raise ValueError('workflowのパス変更はファイル編集後に再起動してください')
                ex.clothing.migrate(obj,ll);obj,changes=selector_repair.reconcile(obj,ll);validate(obj,ll,ww);c=obj;path=ROOT/'config.json';fields['count'].set(str(c['count']));fields['server'].set(c['server']);fields['timeout'].set(str(c['timeout_seconds']));fields['search_seed'].set('' if c.get('search_seed') is None else str(c['search_seed']));duplicates.set(c['avoid_duplicates']);full_body.set(c.get('full_body',False));prevent_idle_sleep.set(c.get('prevent_idle_sleep',True));fields['min_rating'].set(str(c.get('gui_min_rating',4)));fields['mutation'].set(str(c.get('gui_mutation',.25)));fields['cfg'].set(','.join(map(str,c['cfg'])));fields['steps'].set(','.join(map(str,c['steps'])))
                build_bands()
                detail_panel.set(c,lib);build_genes();pose_panel.set(c,lib);anatomy_panel.set(c['anatomy'],lib['anatomy']);asset_panel.set(c,lib);quality_var.set(quality.LABELS[quality.selected(c)]);set_gpu(c)
            if save and active_profile[0] and k not in lib:
                raise ValueError('名前付き設定の編集は「名前付き保存」で保存してください（適用は済んでいます）')
            if save:
                if k in lib and ex.settings.prompt_definition(ROOT,k)!=saved_lib[k]:raise ValueError('外部変更あり。再読み込みしてください: '+k)
                backup_save(path,obj)
                if k in lib:saved_lib[k]=copy.deepcopy(obj)
            if k in lib and changes:messagebox.showwarning('候補設定の修復','\n'.join(changes),parent=win)
            original[0]=text.get('1.0','end-1c');show_source();status.set('JSON '+('保存済み' if save else '適用済み'))
        except Exception as e:messagebox.showerror('JSONエラー',str(e))
    b=ttk.Frame(jf);b.grid(row=4,column=0,sticky='w');ttk.Button(b,text='適用（今回の生成に使用）',command=apply_json).pack(side='left');ttk.Button(b,text='適用して保存',command=lambda:apply_json(True)).pack(side='left');chooser.bind('<<ComboboxSelected>>',switch);render_json()
    def reload_definition(reset=False):
        nonlocal c,lib
        k=active[0]
        if k not in lib:messagebox.showinfo('JSON','プロンプト定義を選択してください');return
        if running:return
        if not messagebox.askyesno('定義更新','選択した定義の未保存編集を破棄して'+('標準に戻しますか？' if reset else 'ディスクから再読み込みしますか？')):return
        try:
            cc,ll,ww=collect()
            path=ROOT/'prompts'/f'{k}.json'
            default=ex.settings.REPO/'defaults'/'prompts'/f'{k}.json'
            obj=ex.settings.read(default) if reset else ex.settings.prompt_definition(ROOT,k)
            ll[k]=obj;ex.validate_definitions(ll);cc,changes=selector_repair.reconcile(cc,ll);validate(cc,ll,ww)
            if reset and path.exists():
                stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                target=ROOT/'settings_backups'/stamp/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target);path.unlink()
            saved_lib[k]=copy.deepcopy(obj);lib=ll;c=cc
            detail_panel.set(c,lib);build_genes();build_bands();pose_panel.set(c,lib);anatomy_panel.set(c['anatomy'],lib['anatomy']);asset_panel.set(c,lib)
            render_json()
            if changes:messagebox.showwarning('候補設定の修復','\n'.join(changes),parent=win)
        except Exception as exc:messagebox.showerror('定義更新エラー',str(exc))
    def diff_definition():
        import difflib
        k=active[0]
        if k not in lib:return
        try:
            default=ex.settings.read(ex.settings.REPO/'defaults'/'prompts'/f'{k}.json')
            a=json.dumps(default,ensure_ascii=False,indent=2).splitlines()
            z=json.dumps(lib[k],ensure_ascii=False,indent=2).splitlines()
            value='\n'.join(difflib.unified_diff(a,z,fromfile='DEFAULT',tofile='現在の適用定義',lineterm='')) or '差分なし'
            dialog=tk.Toplevel(win);dialog.title(k+' 差分');dialog.geometry('850x600')
            content=tk.Text(dialog,wrap='word');content.pack(side='left',fill='both',expand=True)
            scroll=ttk.Scrollbar(dialog,command=content.yview);scroll.pack(side='right',fill='y');content.configure(yscrollcommand=scroll.set)
            content.insert('end',value);content.configure(state='disabled')
        except Exception as exc:messagebox.showerror('差分エラー',str(exc))
    extra=ttk.Frame(jf);extra.grid(row=5,column=0,sticky='w')
    ttk.Button(extra,text='再読み込み',command=reload_definition).pack(side='left')
    ttk.Button(extra,text='差分確認',command=diff_definition).pack(side='left')
    ttk.Button(extra,text='標準に戻す（バックアップ）',command=lambda:reload_definition(True)).pack(side='left')
    def apply_snapshot(data):
        nonlocal c,lib,w,saved_lib
        cc,ll,ww=copy.deepcopy((data['config'],data['prompts'],data['workflow']))
        cc.pop('bodytype',None);ll.pop('bodytype',None)
        ll['safety']=ex.settings.safety_definition(ex.settings.read(ex.settings.REPO/'defaults/prompts/safety.json'),ll['safety'])
        ex.clothing.migrate(cc,ll);ex.scene_genes.migrate(cc);validate(cc,ll,ww);c,lib,w=cc,ll,ww;saved_lib=copy.deepcopy(ll)
        for key,value in {'count':c['count'],'server':c['server'],'timeout':c['timeout_seconds'],'search_seed':c.get('search_seed'),'min_rating':c.get('gui_min_rating',4),'mutation':c.get('gui_mutation',.25),'cfg':','.join(map(str,c['cfg'])),'steps':','.join(map(str,c['steps'])),'checkpoint':w['17']['inputs']['ckpt_name'],'width':w['11']['inputs']['width'],'height':w['11']['inputs']['height'],'sampler_name':w['14']['inputs']['sampler_name'],'scheduler':w['14']['inputs']['scheduler'],'denoise':w['14']['inputs']['denoise']}.items():fields[key].set('' if value is None else str(value))
        duplicates.set(c['avoid_duplicates']);full_body.set(c.get('full_body',False));prevent_idle_sleep.set(c.get('prevent_idle_sleep',True))
        build_bands();build_genes();detail_panel.set(c,lib);pose_panel.set(c,lib);anatomy_panel.set(c['anatomy'],lib['anatomy']);asset_panel.set(c,lib);quality_var.set(quality.LABELS[quality.selected(c)]);set_gpu(c)
        chooser.configure(values=list(lib)+['workflow_raw','config_raw']);active[0]='base';filevar.set('base');render_json()
    def save_shared_changes(ll):
        changes=ex.settings.changed_prompts(ll,saved_lib)
        for k in changes:
            if ex.settings.prompt_definition(ROOT,k)!=saved_lib[k]:raise ValueError('外部変更あり。再読み込みしてください: '+k)
        for k,data in changes.items():
            backup_save(ROOT/'prompts'/f'{k}.json',data);saved_lib[k]=copy.deepcopy(data)
    def save_profile():
        if running:return
        try:
            if text.get('1.0','end-1c')!=original[0]:raise ValueError('JSONの未適用編集を先に適用してください')
            name=profile_var.get().strip();cc,ll,ww=collect()
            if ex.settings.changed_prompts(ll,saved_lib):
                if not messagebox.askyesno('共通定義の保存','変更したプロンプト定義を全名前付き設定共通のlocal定義として保存しますか？',parent=win):return
                save_shared_changes(ll)
            data=profiles.snapshot(cc,ll,ww)
            if loaded_profile[0] is not None and cc.get('asset_workflows')==loaded_profile[0]['config'].get('asset_workflows'):
                data['asset_workflows']=copy.deepcopy(loaded_profile[0]['asset_workflows'])
            profiles.save(name,data);active_profile[0]=name;loaded_profile[0]=data
            profile_combo.configure(values=profiles.listing());profile_var.set(name);profile_status.set('使用中: '+name);show_source();status.set('名前付き設定を保存しました');gallery.refresh()
        except Exception as exc:messagebox.showerror('名前付き保存',str(exc))
    def load_profile(automatic=False):
        if running:return
        try:
            name=profile_var.get().strip();data=profiles.load(name)
            if not automatic and not messagebox.askyesno('設定切替','現在の未保存編集を破棄して読み込みますか？'):return
            apply_snapshot(data);active_profile[0]=name;loaded_profile[0]=data;profile_status.set('使用中: '+name);show_source();gallery.refresh();status.set('設定を読み込みました（共通定義）')
            if data.get('definition_changes'):messagebox.showwarning('選択候補の更新','\n'.join(data['definition_changes']),parent=win)
        except Exception as exc:
            if automatic:
                profile_var.set('');status.set('前回の名前付き設定を復元できませんでした。通常設定で起動: '+str(exc))
            else:messagebox.showerror('設定読込',str(exc))
    ttk.Button(profile_bar,text='名前付き保存',command=save_profile).pack(side='left')
    ttk.Button(profile_bar,text='読込',command=load_profile).pack(side='left')
    def preview_prompt():
        try:
            cc,ll,ww=collect();result=ex.preview(cc,ll,cc.get('search_seed'))
            dialog=tk.Toplevel(win);dialog.title('プロンプト確認（抽選例・API送信なし）');dialog.geometry('950x680')
            content=tk.Text(dialog,wrap='word');content.pack(side='left',fill='both',expand=True)
            scroll=ttk.Scrollbar(dialog,command=content.yview);scroll.pack(side='right',fill='y');content.configure(yscrollcommand=scroll.set)
            content.insert('end','Positive Prompt\n'+result['positive_prompt']+'\n\nNegative Prompt\n'+result['negative_prompt']+'\n\n生成パラメータ・変更履歴\n'+json.dumps({'genes':result['genes'],'prompt_trace':result['prompt_trace']},ensure_ascii=False,indent=2))
            content.configure(state='disabled')
        except Exception as e:messagebox.showerror('確認エラー',str(e))
    ttk.Button(b,text='プロンプト確認（抽選例）',command=preview_prompt).pack(side='left')
    # Gallery and ratings
    gallery=gallery_gui.Gallery(tabs['gallery'],ROOT,ex.catalog,ex.rate)
    def gallery_visible():
        return not access_lock.locked and book.select()==str(tabs['gallery'])
    def saved_image(path,meta,stamp):
        events.put(('image_record',(path,meta,stamp)))
    def launch(evolve=False,dry=False):
        nonlocal running,stop_event,worker
        if running:return
        try:
            if text.get('1.0','end-1c')!=original[0]:raise ValueError('JSONタブの未適用編集を先に適用してください')
            snapshot=collect();profile_name=active_profile[0];profile_data=None;profile_folder=None
            sweep=ex.comparison_values(snapshot[0])
            if sweep and evolve:raise ValueError('all比較は通常生成を使用してください')
            if sweep:
                total=ex.comparison_total(snapshot[0]['count'],sweep)
                if not messagebox.askyesno('描画タッチ比較',f'目標 {snapshot[0]["count"]}枚 → {len(sweep)}画風 × {total//len(sweep)}周 = {total}枚。周回内は同条件、周回ごとに再抽選します。',parent=win):return
            if profile_name:
                # Reload external definitions before starting, but never discard in-memory edits silently.
                disk=ex.load_definitions(ROOT)
                if disk!=saved_lib:
                    raise ValueError('共通プロンプト定義に外部変更があります。名前付き設定を再読込するかJSONタブで再読み込みしてください。')
            if profile_name:
                profile_data=profiles.snapshot(*snapshot)
                if loaded_profile[0] is not None and snapshot[0].get('asset_workflows')==loaded_profile[0]['config'].get('asset_workflows'):profile_data['asset_workflows']=copy.deepcopy(loaded_profile[0]['asset_workflows'])
                profiles.save(profile_name,profile_data);loaded_profile[0]=copy.deepcopy(profile_data)
                profile_data['name']=profile_name;profile_folder=profiles.directory(profile_name)
            a=ex.parser().parse_args([]);a.evolve=evolve;a.dry_run=dry;a.min_rating=int(fields['min_rating'].get());a.mutation=float(fields['mutation'].get())
            if not 1<=a.min_rating<=5 or not 0<=a.mutation<=1:raise ValueError('評価1～5、変異率0～1')
        except Exception as e:messagebox.showerror('設定エラー',str(e));return
        running=True;stop_event=threading.Event();cancel=stop_event;status.set('生成計画を作成中…')
        live=queue.Queue(maxsize=1)
        initial_count=snapshot[0]['count']
        def publish_live():
            if not running or cancel.is_set() or dry or not profile_folder or sweep:return
            try:
                if text.get('1.0','end-1c')!=original[0]:raise ValueError('JSON未適用')
                current=collect()
                if ex.comparison_values(current[0]):raise ValueError('all比較への変更は次回生成から適用')
                data=profiles.snapshot(*current)
                if current[0].get('asset_workflows')==profile_data['config'].get('asset_workflows'):data['asset_workflows']=copy.deepcopy(profile_data['asset_workflows'])
                # Connection, cooling, sleep policy and batch size remain fixed for this run.
                for k in ('server','timeout_seconds','gpu_cooling','prevent_idle_sleep','count'):data['config'][k]=profile_data['config'][k]
                try:live.get_nowait()
                except queue.Empty:pass
                live.put_nowait(data)
            except Exception:pass # temporarily invalid edits are never submitted
            win.after(400,publish_live)
        if profile_folder and not dry and not sweep:win.after(400,publish_live)
        stop_button.state(['!disabled'])
        for b in run_buttons:b.state(['disabled'])
        def work():
            try:
                with prevent_sleep(not dry and snapshot[0].get('prevent_idle_sleep',True),notify=lambda msg:events.put(('power_warning',msg))) as awake:
                    if awake:events.put(('progress','自動スリープ抑止中'))
                    from contextlib import nullcontext
                    with (ex.old.run_lock(profile_folder) if profile_folder else nullcontext()),ex.old.run_lock(ex.image_store.directory(ROOT)):
                        if profile_folder and not dry and not sweep:
                            # Preserve earlier plans; new images receive unused slots.
                            data={k:v for k,v in profile_data.items() if k!='name'}
                            done=0;plans=[]
                            # Plan one image at a time. Never modify an already submitted plan.
                            # Keep inter-image cooling even though each execution has one plan.
                            for i in range(initial_count):
                                if cancel.is_set():break
                                try:data=live.get_nowait()
                                except queue.Empty:pass
                                profiles.save_locked(profile_folder,profile_name,data)
                                current=copy.deepcopy(data);current['name']=profile_name
                                aa=copy.copy(a);aa.count=1;aa.min_rating=current['config'].get('gui_min_rating',4);aa.mutation=current['config'].get('gui_mutation',.25)
                                # Fresh search seed per image when fixed seed is set, deterministically offset.
                                seed=current['config'].get('search_seed')
                                if seed is not None:aa.search_seed=seed+i
                                folder,batch=ex.plan(aa,(current['config'],current['prompts'],current['workflow']),profile_folder=profile_folder,profile_data=current)
                                plans.extend(batch)
                                events.put(('progress',f'生成 {i+1}/{initial_count}枚 | {profile_name}'))
                                completed=ex.old._execute_plans(snapshot[0]['server'],folder,batch,snapshot[0]['timeout_seconds'],stop_event=cancel,gpu_config=snapshot[0].get('gpu_cooling'),on_gpu=lambda msg:events.put(('progress',msg)),on_image_saved=saved_image)
                                if not completed:break
                                done+=len(completed)
                                events.put(('progress',f'生成完了 {done}/{initial_count}枚 | {profile_name}'))
                                if i+1<initial_count and not cancel.is_set():
                                    gc=gpu_cooling.settings(snapshot[0].get('gpu_cooling'))
                                    if gc['enabled']:cancel.wait(gc['rest_seconds'])
                            msg=f'終了: {done}/{initial_count}枚 | {profile_name}'
                        else:
                            folder,plans=ex.plan(a,snapshot,stop_event=cancel,profile_folder=profile_folder,profile_data=profile_data)
                            if not dry:
                                execute=ex.old._execute_plans
                                kwargs={}
                                execute(snapshot[0]['server'],folder,plans,snapshot[0]['timeout_seconds'],stop_event=cancel,on_progress=lambda n,total:events.put(('progress',f'生成完了 {n}/{total}枚')),gpu_config=snapshot[0].get('gpu_cooling'),on_gpu=lambda msg:events.put(('progress',msg)),on_image_saved=saved_image,**kwargs)
                            done=sum(m.get('status')=='completed' for m in plans)
                            msg=f'計画完了: {len(plans)}枚 | {folder.name}' if dry else f'終了: {done}/{len(plans)}枚 | {folder.name}'
            except Exception as e:traceback.print_exc();msg=f'エラー: {type(e).__name__}: {e}'
            events.put(('done',msg))
        worker=threading.Thread(target=work,daemon=False,name='generation');worker.start()
    def diagnostics_dialog():
        from run_diagnostics import summarize,read_events
        logs=[p for kind in ('experiments','evolution','derived','profiles') for p in (ROOT/kind).glob('*/run_events.jsonl')]
        if (ROOT/'images'/'run_events.jsonl').is_file():logs.append(ROOT/'images'/'run_events.jsonl')
        folders=sorted((p.parent for p in logs),key=lambda p:(p/'run_events.jsonl').stat().st_mtime,reverse=True)
        if not folders:messagebox.showinfo('生成診断','診断ログはまだありません。');return
        win2=tk.Toplevel(win);win2.title('生成診断');win2.geometry('950x600')
        chosen=tk.StringVar(value=str(folders[0].relative_to(ROOT)))
        combo=ttk.Combobox(win2,textvariable=chosen,values=[str(p.relative_to(ROOT)) for p in folders],state='readonly');combo.pack(fill='x')
        summary=ttk.Label(win2,wraplength=900);summary.pack(fill='x')
        body=ttk.Frame(win2);body.pack(fill='both',expand=True)
        log=tk.Text(body,wrap='word');log.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(body,command=log.yview);sb.pack(side='right',fill='y');log.configure(yscrollcommand=sb.set)
        def update(event=None):
            folder=ROOT/chosen.get();summary.configure(text=summarize(folder));log.configure(state='normal');log.delete('1.0','end')
            for row in read_events(folder)[-500:]:log.insert('end',json.dumps(row,ensure_ascii=False)+'\n')
            log.configure(state='disabled');log.see('end')
        combo.bind('<<ComboboxSelected>>',update);ttk.Button(win2,text='更新',command=update).pack();update()
    ttk.Button(basic,text='生成診断ログ',command=diagnostics_dialog).grid(row=14,column=0,sticky='w')
    def resume_dialog():
        nonlocal running,stop_event
        if running:return
        runs=resume.list_runs(ROOT)
        if not runs:messagebox.showinfo('生成再開','再開可能な未完了実験がありません。');return
        dialog=tk.Toplevel(win);dialog.title('再開する実験を選択');dialog.geometry('700x350');dialog.transient(win);dialog.grab_set()
        lb=tk.Listbox(dialog,exportselection=False);lb.pack(fill='both',expand=True,padx=8,pady=8)
        for folder,done,total in runs:lb.insert('end',f'{folder.parent.name}/{folder.name} | {done}/{total}枚 完了')
        lb.selection_set(0)
        def start():
            nonlocal running,stop_event,worker
            picked=lb.curselection()
            if not picked:return
            folder=runs[picked[0]][0];dialog.destroy()
            running=True;stop_event=threading.Event();cancel=stop_event
            stop_button.state(['!disabled'])
            for b in run_buttons:b.state(['disabled'])
            status.set('保存済み計画を読み込み中…')
            keep_awake=prevent_idle_sleep.get()
            try:gpu_config=get_gpu()
            except ValueError as exc:
                running=False;stop_button.state(['disabled'])
                for b in run_buttons:b.state(['!disabled'])
                messagebox.showerror('GPU設定',str(exc));return
            def work():
                try:
                    with prevent_sleep(keep_awake,notify=lambda msg:events.put(('power_warning',msg))) as awake:
                        if awake:events.put(('progress','自動スリープ抑止中'))
                        _,plans=resume.run(folder,cancel,lambda n,total:events.put(('progress',f'再開: {n}/{total}枚完了')),ROOT,prevent_idle_sleep=False,gpu_config=gpu_config,on_gpu=lambda msg:events.put(('progress',msg)),on_image_saved=saved_image)
                    done=sum(m.get('status')=='completed' for m in plans)
                    failed=next((m.get('error','不明') for m in plans if m.get('status')=='interrupted_or_failed'),None)
                    msg=f'再開結果: {done}/{len(plans)}枚 | {folder.name}'+(' | '+failed if failed else '')
                except Exception as e:traceback.print_exc();msg=f'再開エラー: {type(e).__name__}: {e}'
                events.put(('done',msg))
            worker=threading.Thread(target=work,daemon=False,name='resume');worker.start()
        ttk.Button(dialog,text='選択した実験を再開',command=start).pack(pady=6)
    manager_tab=ttk.Frame(book,padding=8);book.add(manager_tab,text='キャラクター管理')
    character_manager_gui.panel(manager_tab,ROOT)
    temp_tab=ttk.Frame(book,padding=12);book.add(temp_tab,text='ComfyUI設定')
    def sync_temp(data):
        save_comfy_output.set(data['save_comfy_output']);delete_temp.set(data['delete_comfy_temp']);temp_dir.set(data['comfy_temp_dir'])
    temp_settings_gui.panel(temp_tab,ROOT,lambda:running,on_save=sync_temp)
    def poll():
        nonlocal running
        try:
            while True:
                kind,msg=events.get_nowait()
                if kind=='image_record':
                    gallery.add_saved(*msg);temp_update(msg[1]);continue
                if kind=='power_warning' and not access_lock.locked:
                    messagebox.showwarning('電源管理',msg,parent=win)
                if kind=='done' or not (stop_event is not None and stop_event.is_set()):status.set(msg)
                if kind=='done':
                    running=False
                    stop_button.state(['disabled'])
                    for b in run_buttons:b.state(['!disabled'])
        except queue.Empty:pass
        try:gallery.flush_updates(gallery_visible())
        except Exception:traceback.print_exc()
        win.after(200,poll)
    def stop():
        if running and stop_event is not None:
            stop_event.set();stop_button.state(['disabled'])
            status.set('途中終了を要求しました。計画を保存し、実行中の1枚があれば完成後に停止します…')
    run_buttons=[]
    for label,fn in [('ランダム生成',lambda:launch()),('進化探索',lambda:launch(True)),('Dry-run（計画のみ）',lambda:launch(dry=True))]:
        b=ttk.Button(bottom,text=label,command=fn);b.grid(row=0,column=len(run_buttons),sticky='ew',padx=3,pady=2);run_buttons.append(b)
    resume_button=ttk.Button(bottom,text='生成再開',command=resume_dialog);resume_button.grid(row=1,column=0,sticky='ew',padx=3,pady=2);run_buttons.append(resume_button)
    stop_button=ttk.Button(bottom,text='途中終了',command=stop);stop_button.grid(row=1,column=1,sticky='ew',padx=3,pady=2);stop_button.state(['disabled'])
    ttk.Button(bottom,text='設定を保存',command=save_settings).grid(row=1,column=2,sticky='ew',padx=3,pady=2)
    ttk.Button(bottom,text='操作ロック',command=access_lock.lock).grid(row=2,column=0,columnspan=3,sticky='ew',padx=3,pady=2)
    for col in range(3):bottom.columnconfigure(col,weight=1)
    def close():
        if access_lock.locked:return
        # No modal confirmation. Signal cooperative cancellation and close Tk immediately.
        # The non-daemon worker uses only snapshots and a queue, so it can finish without Tk.
        if running and stop_event is not None:stop_event.set()
        try:gui_session.save(active_profile[0],ROOT)
        except OSError as exc:print('GUI session save failed:',str(exc),flush=True)
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);win.after(200,poll)
    last_profile=gui_session.read(ROOT)
    if last_profile is not None:
        def restore_profile():
            if last_profile not in profiles.listing(ROOT):
                status.set('前回の名前付き設定が見つからないため通常設定で起動しました');return
            profile_var.set(last_profile);load_profile(automatic=True)
        win.after(0,restore_profile)
    elif repairs:
        def notify_repairs():
            messagebox.showwarning('候補設定の修復','定義に存在しない選択をメモリ上で修復しました。生成前に確認し、必要なら設定を保存してください。\n\n'+'\n'.join(repairs),parent=win)
        win.after(0,notify_repairs)
    win.mainloop()
    # Keep Tcl objects on the main thread until generation has safely finished.
    # No UI callbacks are needed after close; drain the final status to the console.
    if worker is not None and worker.is_alive():
        print('Window closed; finishing the submitted image and saving the remaining plan.',flush=True)
        worker.join()
    while True:
        try:kind,msg=events.get_nowait()
        except queue.Empty:break
        if kind in ('done','power_warning'):print(msg,flush=True)
