"""CharacterExplorer v0.7.2 settings and gallery UI; standard library only."""
import copy, json, math, queue, threading, traceback, shutil, datetime, os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import explorer as ex
import pose_gui
import anatomy_gui
import assets_gui
import quick_gui
import quick_settings as qs
import quality
from paths import workflow_path
ROOT=ex.ROOT


def validate(c,lib,w):
    ex.old.assert_nodes(w)
    quality.effective(c,w)
    a=ex.parser().parse_args([])
    d=ex.domains(a,c,lib)
    if not 1<=c['count']<=10000: raise ValueError('枚数は1～10000')
    if not c['server'].startswith(('http://','https://')): raise ValueError('API URLが不正です')
    if c['timeout_seconds']<=0: raise ValueError('タイムアウトは正数')
    if not d['cfg'] or any(not math.isfinite(x) or not 0<=x<=100 for x in d['cfg']): raise ValueError('CFGが不正です')
    if not d['steps'] or any(type(x)!=int or not 1<=x<=10000 for x in d['steps']): raise ValueError('Stepsが不正です')
    for k in ex.NUMBERS:
        for n in range(int(k=='mechanical'),101):
            if sum(b['min']<=n<=b['max'] for b in lib[k])!=1: raise ValueError(f'{k}: 範囲の重複・欠落 {n}')
    for k in ('width','height'):
        n=w['11']['inputs'][k]
        if type(n)!=int or n<64 or n>8192 or n%8: raise ValueError('解像度は64～8192、8の倍数')
    den=w['14']['inputs']['denoise']
    if not 0<=den<=1: raise ValueError('Denoiseは0～1')
    g={k:v[0] for k,v in d.items()};kind,style=ex.assets.selection(c)
    if kind=='character':ex.prompt(g,lib,'standard' if style=='chibi4' and c['expression']=='fashion' else ex.expression.selected(c))
    else:ex.assets.prompt(g,lib,kind,style)
    return d


def gui():
    c,lib=ex.load(); w=ex.old.load_json(workflow_path(ROOT,c['workflow'])); validate(c,lib,w)
    win=tk.Tk(); win.title('CharacterExplorer v0.7.2'); win.geometry('1150x850'); win.minsize(850,650)
    status=tk.StringVar(value='準備完了'); events=queue.Queue(); running=False; image_ref=None; items=[]
    book=ttk.Notebook(win);book.pack(fill='both',expand=True,padx=8,pady=8)
    tabs={}
    show_details=tk.BooleanVar(value=False)
    for k,label in [('quick','かんたん設定'),('genes','外観'),('assets','装備'),('basic','詳細・探索'),('pose','詳細・姿勢'),('anatomy','詳細・機械化'),('workflow','詳細・モデル'),('json','詳細・JSON'),('gallery','画像・評価')]:
        f=ttk.Frame(book,padding=10);book.add(f,text=label);tabs[k]=f
    fields={}; choices={}; modes={}; nums={}; dirty={}; json_paths={}; editors={}; loaded_text={}
    def entry(parent,key,label,value,row,col=0,width=30):
        ttk.Label(parent,text=label).grid(row=row,column=col,sticky='w',padx=5,pady=5)
        v=tk.StringVar(value=str(value)); fields[key]=v; ttk.Entry(parent,textvariable=v,width=width).grid(row=row,column=col+1,sticky='ew',padx=5,pady=5);return v
    basic=tabs['basic'];basic.columnconfigure(1,weight=1)
    entry(basic,'count','生成枚数',c['count'],0);entry(basic,'search_seed','探索Seed（空欄=毎回ランダム）',c.get('search_seed') if c.get('search_seed') is not None else '',1)
    entry(basic,'server','ComfyUI API URL',c['server'],2);entry(basic,'timeout','1枚の待機上限（秒）',c['timeout_seconds'],3)
    entry(basic,'min_rating','親の最低評価（1～5）',c.get('gui_min_rating',4),4);entry(basic,'mutation','突然変異率（0～1）',c.get('gui_mutation',.25),5)
    duplicates=tk.BooleanVar(value=c.get('avoid_duplicates',True));ttk.Checkbutton(basic,text='同一API条件の重複を回避',variable=duplicates).grid(row=6,column=0,columnspan=2,sticky='w',pady=5)
    for i,(k,label) in enumerate([('exposure','露出度 0～100'),('mechanical','機械度 1～100'),('gender','性別表現 0=男性的 / 50=中性的 / 100=女性的'),('gearquality','装備品質 0～100')],7):
        s=c[k]; f=ttk.LabelFrame(basic,text=label,padding=6);f.grid(row=i,column=0,columnspan=2,sticky='ew',pady=5)
        mode=tk.StringVar(value=s['mode']);lo=tk.StringVar(value=str(s.get('min',s.get('value',int(k=='mechanical')))));hi=tk.StringVar(value=str(s.get('max',s.get('value',100))));fixed=tk.StringVar(value=str(s.get('value',s.get('min',50))));nums[k]=(mode,lo,hi,fixed)
        ttk.Combobox(f,textvariable=mode,values=['random','fixed'],state='readonly',width=10).pack(side='left');
        for label,v in [('最小',lo),('最大',hi),('固定値',fixed)]:
            ttk.Label(f,text=label).pack(side='left',padx=6);ttk.Entry(f,textvariable=v,width=6).pack(side='left')
    ttk.Label(basic,text='random=範囲内から抽選、fixed=固定値。画像Seedは従来どおり毎画像ランダム。',wraplength=850).grid(row=11,column=0,columnspan=2,sticky='w')
    expression_var=tk.StringVar(value=ex.expression.MODES[ex.expression.selected(c)])
    ttk.Label(basic,text='表現モード（固定）').grid(row=12,column=0,sticky='w')
    ttk.Combobox(basic,textvariable=expression_var,values=list(ex.expression.MODES.values()),state='readonly').grid(row=12,column=1,sticky='ew')
    ttk.Label(basic,text='衣装がlegacy以外の場合は露出度指定を使用しません。素体では装備品質も適用しません。',wraplength=850).grid(row=13,column=0,columnspan=2,sticky='w')
    genes=tabs['genes'];genes.columnconfigure(0,weight=1);genes.columnconfigure(1,weight=1)
    labels={'color':'衣装色','material':'材質','pose':'ポーズ','face':'表情','hairstyle':'髪型','haircolor':'髪色','skincolor':'肌色','eyecolor':'目色','bodytype':'体形','outfit':'衣装種類'}
    gene_frames={}
    def build_genes():
        for child in genes.winfo_children():child.destroy()
        choices.clear();modes.clear();gene_frames.clear()
        for i,k in enumerate(ex.CATEGORIES):
            f=ttk.LabelFrame(genes,text=labels[k],padding=5);f.grid(row=i//2,column=i%2,sticky='nsew',padx=4,pady=4);genes.rowconfigure(i//2,weight=1)
            gene_frames[k]=f
            s=c[k];mode=tk.StringVar(value=s['mode']);modes[k]=mode;ttk.Combobox(f,textvariable=mode,values=['random','fixed'],state='readonly',width=10).pack(anchor='w')
            panel=ttk.Frame(f);panel.pack(fill='both',expand=True);box=tk.Listbox(panel,selectmode='multiple',exportselection=False,height=3);box.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(panel,command=box.yview);scroll.pack(side='right',fill='y');box.config(yscrollcommand=scroll.set)
            allowed=[s['value']] if s['mode']=='fixed' else s['candidates'];keys=list(lib[k]);choices[k]=(box,keys)
            for j,key in enumerate(keys):
                box.insert('end',key)
                if key in allowed:box.selection_set(j)
            b=ttk.Frame(f);b.pack(fill='x');ttk.Button(b,text='全選択',command=lambda x=box:x.selection_set(0,'end')).pack(side='left');ttk.Button(b,text='全解除',command=lambda x=box:x.selection_clear(0,'end')).pack(side='left')
    build_genes()
    pose_panel=pose_gui.PosePanel(tabs['pose'],ROOT,c)
    anatomy_panel=anatomy_gui.Panel(tabs['anatomy'],c)
    asset_panel=assets_gui.Panel(tabs['assets'],c,lib)
    action_frame=ttk.LabelFrame(tabs['pose'],text='全身姿勢ライブラリ（independent=従来の独立遺伝子）',padding=4)
    action_frame.pack(fill='x')
    action_mode=tk.StringVar()
    ttk.Combobox(action_frame,textvariable=action_mode,values=['fixed','random'],state='readonly',width=10).pack(side='left')
    action_box=tk.Listbox(action_frame,selectmode='multiple',exportselection=False,height=5)
    action_box.pack(side='left',fill='x',expand=True)
    action_scroll=ttk.Scrollbar(action_frame,command=action_box.yview)
    action_scroll.pack(side='right',fill='y');action_box.configure(yscrollcommand=action_scroll.set)
    action_keys=['independent']
    def set_actions(s):
        action_mode.set(s['mode'])
        action_keys[:]=['independent',*lib['action_pose']]
        action_box.delete(0,'end')
        chosen=[s['value']] if s['mode']=='fixed' else s['candidates']
        for i,k in enumerate(action_keys):
            action_box.insert('end',k if k=='independent' else lib['action_pose'][k]['group']+' | '+k)
            if k in chosen:action_box.selection_set(i)
    def get_actions():
        chosen=[action_keys[i] for i in action_box.curselection()]
        mode=action_mode.get()
        if not chosen or (mode=='fixed' and len(chosen)!=1):raise ValueError('全身姿勢: fixedは1候補、randomは1候補以上')
        return {'mode':mode,'value':chosen[0]} if mode=='fixed' else {'mode':mode,'candidates':chosen}
    set_actions(c['action_pose'])
    wf=tabs['workflow'];wf.columnconfigure(1,weight=1)
    entry(wf,'checkpoint','Checkpointファイル名',w['17']['inputs']['ckpt_name'],0)
    for i,k in enumerate(['width','height'],1):entry(wf,k,k,w['11']['inputs'][k],i)
    for i,k in enumerate(['sampler_name','scheduler','denoise'],3):entry(wf,k,k,w['14']['inputs'][k],i)
    entry(wf,'cfg','CFG候補（カンマ区切り）',','.join(map(str,c['cfg'])),6);entry(wf,'steps','Steps候補（カンマ区切り）',','.join(map(str,c['steps'])),7)
    ttk.Label(wf,text='モデル名・Sampler・SchedulerはComfyUI側で利用可能な値を指定してください。Batch sizeは1固定。',wraplength=850).grid(row=8,column=0,columnspan=2,sticky='w')
    ttk.Label(wf,text='画質（生成ごとに固定）').grid(row=9,column=0,sticky='w',padx=5,pady=5)
    quality_var=tk.StringVar(value=quality.LABELS[quality.selected(c)])
    ttk.Combobox(wf,textvariable=quality_var,values=list(quality.LABELS.values()),state='readonly').grid(row=9,column=1,sticky='ew',padx=5)
    ttk.Label(wf,text='高・最高品質は標準解像度で構図を生成し、潜在画像を1.5倍・2倍に拡大して低Denoiseで精細化します。まず1枚で試してください。',wraplength=850).grid(row=10,column=0,columnspan=2,sticky='w')
    quick_panel=quick_gui.Panel(tabs['quick'],c,lib,asset_panel,quality_var,fields['count'],quality.LABELS)
    def visibility(*args):
        current=book.select()
        kind=asset_panel.kind.get()
        visible={'quick','gallery'}
        if kind=='character':visible.add('genes')
        else:visible.add('assets')
        if show_details.get():
            visible.update(('basic','workflow','json'))
            if kind=='character':visible.update(('pose','anatomy'))
        if current and not any(str(tabs[k])==current for k in visible):book.select(tabs['quick'])
        for k,t in tabs.items():
            if k in visible:book.add(t)
            else:book.hide(t)
    ttk.Checkbutton(tabs['quick'],text='詳細設定を表示',variable=show_details,command=visibility).grid(row=8,column=0,columnspan=2,sticky='w',padx=8)
    asset_panel.kind.trace_add('write',visibility)
    def gene_visibility(*args):
        for k in ('pose','outfit'):
            if k not in gene_frames:continue
            var=quick_panel.pose if k=='pose' else quick_panel.outfit
            if show_details.get() and var.get()==qs.CUSTOM:gene_frames[k].grid()
            else:gene_frames[k].grid_remove()
    for var in (show_details,quick_panel.pose,quick_panel.outfit):var.trace_add('write',gene_visibility)
    visibility();gene_visibility()
    def collect():
        cc=asset_panel.get(copy.deepcopy(c));ww=copy.deepcopy(w);cc['pose_control']=pose_panel.get() if cc['asset_type']=='character' and quick_panel.pose.get()==qs.CUSTOM else cc.get('pose_control',ex.pg.defaults());cc['anatomy']=anatomy_panel.get() if cc['asset_type']=='character' and quick_panel.mech.get()==qs.CUSTOM else cc['anatomy'];cc['action_pose']=get_actions() if cc['asset_type']=='character' and quick_panel.pose.get()==qs.CUSTOM else cc['action_pose'];cc['expression']=next(k for k,v in ex.expression.MODES.items() if v==expression_var.get());cc['quality']=next(k for k,v in quality.LABELS.items() if v==quality_var.get())
        for k in ('count','timeout_seconds'):cc[k]=int(fields['timeout' if k=='timeout_seconds' else k].get())
        cc['gui_min_rating']=int(fields['min_rating'].get());cc['gui_mutation']=float(fields['mutation'].get())
        if not 1<=cc['gui_min_rating']<=5 or not 0<=cc['gui_mutation']<=1:raise ValueError('評価1～5、変異率0～1')
        cc['server']=fields['server'].get().strip();text=fields['search_seed'].get().strip();cc['search_seed']=int(text) if text else None;cc['avoid_duplicates']=duplicates.get()
        for k,(mode,lo,hi,fixed) in nums.items():
            if cc['asset_type']!='character' or (k=='exposure' and quick_panel.outfit.get()!=qs.CUSTOM) or (k=='mechanical' and quick_panel.mech.get()!=qs.CUSTOM):continue
            cc[k]={'mode':'fixed','value':int(fixed.get())} if mode.get()=='fixed' else {'mode':'random','min':int(lo.get()),'max':int(hi.get())}
        for k,(box,keys) in choices.items():
            if cc['asset_type']!='character':continue
            if k=='outfit' and quick_panel.outfit.get()!=qs.CUSTOM:continue
            if k=='pose' and (quick_panel.pose.get()!=qs.CUSTOM or cc['pose_control']['mode']=='advanced'):continue
            selected=[keys[i] for i in box.curselection()];mode=modes[k].get()
            if not selected or (mode=='fixed' and len(selected)!=1):raise ValueError(labels[k]+': fixedは1候補、randomは1候補以上を選択')
            cc[k]={'mode':'fixed','value':selected[0]} if mode=='fixed' else {'mode':'random','candidates':selected}
        cc['cfg']=[float(x.strip()) for x in fields['cfg'].get().split(',')];cc['steps']=[int(x.strip()) for x in fields['steps'].get().split(',')]
        ww['17']['inputs']['ckpt_name']=fields['checkpoint'].get().strip()
        for k in ('width','height'):ww['11']['inputs'][k]=int(fields[k].get())
        for k in ('sampler_name','scheduler'):ww['14']['inputs'][k]=fields[k].get().strip()
        ww['14']['inputs']['denoise']=float(fields['denoise'].get());ww['11']['inputs']['batch_size']=1
        cc=quick_panel.apply(cc,lib)
        validate(cc,lib,ww);return cc,copy.deepcopy(lib),ww
    def backup_save(path,data):
        if path.exists():
            stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f');target=ROOT/'settings_backups'/stamp/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
        temp=path.with_name(path.name+'.tmp');ex.old.save_json(temp,data);os.replace(temp,path)
    def save_settings():
        try:
            if text.get('1.0','end-1c')!=original[0]:raise ValueError('JSONタブの未適用編集を先に適用してください')
            cc,ll,ww=collect();backup_save(ROOT/'config.json',cc);backup_save(workflow_path(ROOT,cc['workflow']),ww)
            for k,data in ll.items():
                path=ROOT/'prompts'/f'{k}.json'
                if not path.exists() or ex.old.load_json(path)!=data:backup_save(path,data)
            status.set('設定保存済み（バックアップあり）')
        except Exception as e:messagebox.showerror('設定エラー',str(e))
    # Prompt definitions are editable directly, including all add/remove/replace rules.
    jf=tabs['json'];jf.rowconfigure(2,weight=1);jf.columnconfigure(0,weight=1)
    filevar=tk.StringVar(value='base');ttk.Label(jf,text='JSON定義を編集。適用でメモリに反映、保存でファイルにも反映。').grid(row=0,column=0,sticky='w')
    chooser=ttk.Combobox(jf,textvariable=filevar,values=list(lib)+['workflow_raw','config_raw'],state='readonly');chooser.grid(row=1,column=0,sticky='ew')
    text=tk.Text(jf,wrap='none',undo=True);text.grid(row=2,column=0,sticky='nsew');vs=ttk.Scrollbar(jf,command=text.yview);vs.grid(row=2,column=1,sticky='ns');text.config(yscrollcommand=vs.set);hs=ttk.Scrollbar(jf,orient='horizontal',command=text.xview);hs.grid(row=3,column=0,sticky='ew');text.config(xscrollcommand=hs.set)
    active=['base'];original=['']
    def render_json():
        k=active[0];data=lib[k] if k in lib else (collect()[2] if k=='workflow_raw' else collect()[0]);s=json.dumps(data,ensure_ascii=False,indent=2);text.delete('1.0','end');text.insert('1.0',s);original[0]=s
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
                ll[k]=obj;validate(cc,ll,ww);lib=ll;c=cc;build_genes();set_actions(c['action_pose']);quick_panel.set(c,lib);gene_visibility();path=ROOT/'prompts'/f'{k}.json'
            elif k=='workflow_raw':
                validate(cc,ll,obj);w=obj;path=workflow_path(ROOT,cc['workflow']);fields['checkpoint'].set(w['17']['inputs']['ckpt_name'])
                for q in ('width','height'):fields[q].set(str(w['11']['inputs'][q]))
                for q in ('sampler_name','scheduler','denoise'):fields[q].set(str(w['14']['inputs'][q]))
            else:
                if obj.get('workflow')!=cc['workflow']:raise ValueError('workflowのパス変更はファイル編集後に再起動してください')
                validate(obj,ll,ww);c=obj;path=ROOT/'config.json';fields['count'].set(str(c['count']));fields['server'].set(c['server']);fields['timeout'].set(str(c['timeout_seconds']));fields['search_seed'].set('' if c.get('search_seed') is None else str(c['search_seed']));duplicates.set(c['avoid_duplicates']);fields['min_rating'].set(str(c.get('gui_min_rating',4)));fields['mutation'].set(str(c.get('gui_mutation',.25)));fields['cfg'].set(','.join(map(str,c['cfg'])));fields['steps'].set(','.join(map(str,c['steps'])))
                for q,(mode,lo,hi,fixed) in nums.items():
                    s=c[q];mode.set(s['mode']);lo.set(str(s.get('min',s.get('value',int(q=='mechanical')))));hi.set(str(s.get('max',s.get('value',100))));fixed.set(str(s.get('value',s.get('min',50))))
                build_genes();pose_panel.set(ex.pg.settings(c));anatomy_panel.set(c['anatomy']);asset_panel.set(c);set_actions(c['action_pose']);quality_var.set(quality.LABELS[quality.selected(c)]);expression_var.set(ex.expression.MODES[ex.expression.selected(c)]);quick_panel.set(c,lib);gene_visibility()
            if save:backup_save(path,obj)
            original[0]=text.get('1.0','end-1c');status.set('JSON '+('保存済み' if save else '適用済み'))
        except Exception as e:messagebox.showerror('JSONエラー',str(e))
    b=ttk.Frame(jf);b.grid(row=4,column=0,sticky='w');ttk.Button(b,text='適用（今回の生成に使用）',command=apply_json).pack(side='left');ttk.Button(b,text='適用して保存',command=lambda:apply_json(True)).pack(side='left');chooser.bind('<<ComboboxSelected>>',switch);render_json()
    # Gallery and ratings
    gal=tabs['gallery'];pan=ttk.Panedwindow(gal,orient='horizontal');pan.pack(fill='both',expand=True);left=ttk.Frame(pan);right=ttk.Frame(pan);pan.add(left,weight=1);pan.add(right,weight=2)
    box=tk.Listbox(left,exportselection=False,width=45);box.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(left,command=box.yview);scroll.pack(side='right',fill='y');box.config(yscrollcommand=scroll.set)
    preview=ttk.Label(right);preview.pack(expand=True);info=ttk.Label(right,wraplength=650);info.pack();buttons=ttk.Frame(right);buttons.pack()
    def selected():
        s=box.curselection();return items[s[0]] if s else None
    def show(event=None):
        nonlocal image_ref
        item=selected()
        if not item:return
        p,m=item
        try:
            img=tk.PhotoImage(file=str(p.parent/m['image']));factor=max(1,(img.height()+499)//500,(img.width()+599)//600);image_ref=img.subsample(factor,factor);preview.config(image=image_ref)
        except tk.TclError:preview.config(image='');image_ref=None
        info.config(text=f"{p.parent.name}/{m['image']} | 評価 {m.get('rating') or '-'} | 世代 {m.get('generation','-')}\n{m.get('variant_label','')}\nSeed: {m.get('seed')}\n"+' | '.join(f'{k}={v}' for k,v in m.get('genes',{}).items() if k.startswith('pose_')))
    def refresh():
        prev=selected()[0] if selected() else None;items[:]=ex.catalog();box.delete(0,'end');idx=0
        for i,(p,m) in enumerate(items):
            box.insert('end',f"{m.get('rating') or '-'} ★ | {p.parent.name}/{m['image']} | E:{m.get('exposure','-')} M:{m.get('mechanical','-')}")
            if p==prev:idx=i
        if items:box.selection_set(idx);box.see(idx);show()
    def score(n):
        if selected():
            try:ex.rate(selected()[0],n);refresh()
            except Exception as e:messagebox.showerror('評価エラー',str(e))
    for n in range(1,6):ttk.Button(buttons,text=f'{n} ★',command=lambda n=n:score(n)).pack(side='left')
    ttk.Button(buttons,text='更新',command=refresh).pack(side='left');box.bind('<<ListboxSelect>>',show);refresh()
    def launch(evolve=False,dry=False):
        nonlocal running
        if running:return
        try:
            if text.get('1.0','end-1c')!=original[0]:raise ValueError('JSONタブの未適用編集を先に適用してください')
            snapshot=collect();a=ex.parser().parse_args([]);a.evolve=evolve;a.dry_run=dry;a.min_rating=int(fields['min_rating'].get());a.mutation=float(fields['mutation'].get())
            if not 1<=a.min_rating<=5 or not 0<=a.mutation<=1:raise ValueError('評価1～5、変異率0～1')
        except Exception as e:messagebox.showerror('設定エラー',str(e));return
        running=True;status.set('生成計画を作成中…')
        for b in run_buttons:b.state(['disabled'])
        def work():
            try:
                folder,plans=ex.plan(a,snapshot);events.put(('progress',f'計画 {len(plans)}枚: {folder.name}'))
                if not dry:ex.old.execute_plans(snapshot[0]['server'],folder,plans,snapshot[0]['timeout_seconds'])
                done=sum(m.get('status')=='completed' for m in plans);failed=next((m for m in plans if m.get('status')=='interrupted_or_failed'),None)
                msg=f'計画完了: {len(plans)}枚 | {folder.name}' if dry else f'完了: {done}/{len(plans)}' if done==len(plans) else f'停止: {done}/{len(plans)} | '+(failed.get('error','不明') if failed else '未完了')
            except Exception as e:traceback.print_exc();msg=f'エラー: {type(e).__name__}: {e}'
            events.put(('done',msg))
        threading.Thread(target=work,daemon=True).start()
    def poll():
        nonlocal running
        try:
            while True:
                kind,msg=events.get_nowait();status.set(msg)
                if kind=='done':
                    running=False
                    for b in run_buttons:b.state(['!disabled'])
                    refresh()
        except queue.Empty:pass
        win.after(200,poll)
    bottom=ttk.Frame(win,padding=8);bottom.pack(fill='x');run_buttons=[]
    for label,fn in [('ランダム生成',lambda:launch()),('進化探索',lambda:launch(True)),('Dry-run（計画のみ）',lambda:launch(dry=True))]:
        b=ttk.Button(bottom,text=label,command=fn);b.pack(side='left',padx=3);run_buttons.append(b)
    ttk.Button(bottom,text='設定を保存',command=save_settings).pack(side='left',padx=5);ttk.Label(win,textvariable=status,wraplength=1050).pack(fill='x',padx=8,pady=4)
    def close():
        if running and not messagebox.askyesno('生成中','終了すると生成処理が中断されます。ComfyUI側の実行は残る場合があります。終了しますか？'):return
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);win.after(200,poll);win.mainloop()
