"""CharacterExplorer v0.7.10.5 settings and gallery UI; standard library only."""
import copy, json, math, queue, threading, traceback, shutil, datetime, os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import explorer as ex
import pose_choice_gui
import anatomy_gui
import assets_gui
import quality
import band_gui
import resume
import pixel_gui
import selector_repair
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
    ex.validate_definitions(lib)
    for k in ('width','height'):
        n=w['11']['inputs'][k]
        if type(n)!=int or n<64 or n>8192 or n%8: raise ValueError('解像度は64～8192、8の倍数')
    den=w['14']['inputs']['denoise']
    if not 0<=den<=1: raise ValueError('Denoiseは0～1')
    g={k:v[0] for k,v in d.items()};kind,style=ex.assets.selection(c)
    if kind=='character':ex.prompt(g,lib)
    else:ex.assets.prompt(g,lib,kind,style)
    return d


def gui():
    c,lib=ex.load(); c,repairs=selector_repair.reconcile(c,lib); w=ex.old.load_json(workflow_path(ROOT,c['workflow'])); validate(c,lib,w)
    win=tk.Tk(); win.title('CharacterExplorer v0.7.10.5'); win.geometry('1150x850'); win.minsize(850,650)
    status=tk.StringVar(value='準備完了'); events=queue.Queue(); running=False; stop_event=None; image_ref=None; items=[]
    book=ttk.Notebook(win);book.pack(fill='both',expand=True,padx=8,pady=8)
    tabs={}
    for k,label in [('basic','基本・探索'),('assets','生成対象・画風'),('genes','遺伝子候補'),('pose','姿勢・プリセット'),('anatomy','機械化・身体構造'),('workflow','生成モデル・画質'),('json','プロンプト・詳細JSON'),('gallery','画像・評価')]:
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
    def build_bands():
        for panel in nums.values():panel.frame.destroy()
        nums.clear()
        for i,(k,label) in enumerate([('exposure','露出度'),('mechanical','機械度'),('gender','性別表現'),('gearquality','装備品質')]):
            frame=ttk.LabelFrame(basic,text=label,padding=4);frame.grid(row=7+i//2,column=i%2,sticky='nsew',padx=3,pady=3)
            panel=band_gui.Panel(frame,c[k],lib[k],minimum=int(k=='mechanical'));panel.frame=frame;nums[k]=panel
    build_bands()
    ttk.Label(basic,text='random=選択段階から均等抽選、fixed=1段階固定。',wraplength=850).grid(row=11,column=0,columnspan=2,sticky='w')
    ttk.Label(basic,text='衣装がlegacy以外の場合は露出度指定を使用しません。素体では装備品質も適用しません。',wraplength=850).grid(row=13,column=0,columnspan=2,sticky='w')
    genes=tabs['genes'];genes.columnconfigure(0,weight=1);genes.columnconfigure(1,weight=1)
    labels={'color':'衣装色','material':'材質','pose':'ポーズ','face':'表情','hairstyle':'髪型','haircolor':'髪色','skincolor':'肌色','eyecolor':'目色','bodytype':'体形','outfit':'衣装種類'}
    def build_genes():
        for child in genes.winfo_children():child.destroy()
        choices.clear();modes.clear()
        for i,k in enumerate(k for k in ex.CATEGORIES if k!='pose'):
            f=ttk.LabelFrame(genes,text=labels[k],padding=5);f.grid(row=i//2,column=i%2,sticky='nsew',padx=4,pady=4);genes.rowconfigure(i//2,weight=1)
            s=c[k];mode=tk.StringVar(value=s['mode']);modes[k]=mode;ttk.Combobox(f,textvariable=mode,values=['random','fixed'],state='readonly',width=10).pack(anchor='w')
            panel=ttk.Frame(f);panel.pack(fill='both',expand=True);box=tk.Listbox(panel,selectmode='multiple',exportselection=False,height=3);box.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(panel,command=box.yview);scroll.pack(side='right',fill='y');box.config(yscrollcommand=scroll.set)
            allowed=[s['value']] if s['mode']=='fixed' else s['candidates'];keys=list(lib[k]);choices[k]=(box,keys)
            for j,key in enumerate(keys):
                box.insert('end',key+' | '+', '.join(lib[k][key].get('positive_add',[])))
                if key in allowed:box.selection_set(j)
            b=ttk.Frame(f);b.pack(fill='x');ttk.Button(b,text='全選択',command=lambda x=box:x.selection_set(0,'end')).pack(side='left');ttk.Button(b,text='全解除',command=lambda x=box:x.selection_clear(0,'end')).pack(side='left')
    build_genes()
    pose_panel=pose_choice_gui.Panel(tabs['pose'],ROOT,c,lib)
    anatomy_panel=anatomy_gui.Panel(tabs['anatomy'],c,lib['anatomy'])
    asset_panel=assets_gui.Panel(tabs['assets'],c,lib)
    wf=tabs['workflow'];wf.columnconfigure(1,weight=1)
    entry(wf,'checkpoint','Checkpointファイル名',w['17']['inputs']['ckpt_name'],0)
    for i,k in enumerate(['width','height'],1):entry(wf,k,k,w['11']['inputs'][k],i)
    for i,k in enumerate(['sampler_name','scheduler','denoise'],3):entry(wf,k,k,w['14']['inputs'][k],i)
    entry(wf,'cfg','CFG候補（カンマ区切り）',','.join(map(str,c['cfg'])),6);entry(wf,'steps','Steps候補（カンマ区切り）',','.join(map(str,c['steps'])),7)
    ttk.Label(wf,text='モデル名・Sampler・SchedulerはComfyUI側で利用可能な値を指定してください。Batch sizeは1固定。',wraplength=850).grid(row=8,column=0,columnspan=2,sticky='w')
    ttk.Label(wf,text='画質（生成ごとに固定）').grid(row=9,column=0,sticky='w',padx=5,pady=5)
    quality_var=tk.StringVar(value=quality.LABELS[quality.selected(c)])
    ttk.Combobox(wf,textvariable=quality_var,values=list(quality.LABELS.values()),state='readonly').grid(row=9,column=1,sticky='ew',padx=5)
    ttk.Label(wf,text='高・最高品質は解像度とStepsを増やす単段生成です。まず1枚で試してください。',wraplength=850).grid(row=10,column=0,columnspan=2,sticky='w')
    def collect():
        cc=asset_panel.get(copy.deepcopy(c));ww=copy.deepcopy(w);cc=pose_panel.get(cc);cc['anatomy']=anatomy_panel.get();cc['quality']=next(k for k,v in quality.LABELS.items() if v==quality_var.get())
        for k in ('count','timeout_seconds'):cc[k]=int(fields['timeout' if k=='timeout_seconds' else k].get())
        cc['gui_min_rating']=int(fields['min_rating'].get());cc['gui_mutation']=float(fields['mutation'].get())
        if not 1<=cc['gui_min_rating']<=5 or not 0<=cc['gui_mutation']<=1:raise ValueError('評価1～5、変異率0～1')
        cc['server']=fields['server'].get().strip();text=fields['search_seed'].get().strip();cc['search_seed']=int(text) if text else None;cc['avoid_duplicates']=duplicates.get()
        for k,panel in nums.items():cc[k]=panel.get()
        for k,(box,keys) in choices.items():
            selected=[keys[i] for i in box.curselection()];mode=modes[k].get()
            if not selected or (mode=='fixed' and len(selected)!=1):raise ValueError(labels[k]+': fixedは1候補、randomは1候補以上を選択')
            cc[k]={'mode':'fixed','value':selected[0]} if mode=='fixed' else {'mode':'random','candidates':selected}
        cc['cfg']=[float(x.strip()) for x in fields['cfg'].get().split(',')];cc['steps']=[int(x.strip()) for x in fields['steps'].get().split(',')]
        ww['17']['inputs']['ckpt_name']=fields['checkpoint'].get().strip()
        for k in ('width','height'):ww['11']['inputs'][k]=int(fields[k].get())
        for k in ('sampler_name','scheduler'):ww['14']['inputs'][k]=fields[k].get().strip()
        ww['14']['inputs']['denoise']=float(fields['denoise'].get());ww['11']['inputs']['batch_size']=1
        cc.pop('expression',None);cc.pop('refinement_presets',None)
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
                ll[k]=obj;ex.validate_definitions(ll);cc,changes=selector_repair.reconcile(cc,ll);validate(cc,ll,ww);lib=ll;c=cc;build_genes();build_bands();pose_panel.set(c,lib);anatomy_panel.set(c['anatomy'],lib['anatomy']);asset_panel.set(c,lib);path=ROOT/'prompts'/f'{k}.json'
            elif k=='workflow_raw':
                validate(cc,ll,obj);w=obj;path=workflow_path(ROOT,cc['workflow']);fields['checkpoint'].set(w['17']['inputs']['ckpt_name'])
                for q in ('width','height'):fields[q].set(str(w['11']['inputs'][q]))
                for q in ('sampler_name','scheduler','denoise'):fields[q].set(str(w['14']['inputs'][q]))
            else:
                if obj.get('workflow')!=cc['workflow']:raise ValueError('workflowのパス変更はファイル編集後に再起動してください')
                validate(obj,ll,ww);c=obj;path=ROOT/'config.json';fields['count'].set(str(c['count']));fields['server'].set(c['server']);fields['timeout'].set(str(c['timeout_seconds']));fields['search_seed'].set('' if c.get('search_seed') is None else str(c['search_seed']));duplicates.set(c['avoid_duplicates']);fields['min_rating'].set(str(c.get('gui_min_rating',4)));fields['mutation'].set(str(c.get('gui_mutation',.25)));fields['cfg'].set(','.join(map(str,c['cfg'])));fields['steps'].set(','.join(map(str,c['steps'])))
                build_bands()
                build_genes();pose_panel.set(c,lib);anatomy_panel.set(c['anatomy'],lib['anatomy']);asset_panel.set(c,lib);quality_var.set(quality.LABELS[quality.selected(c)])
            if save:backup_save(path,obj)
            if k in lib and changes:messagebox.showwarning('候補設定の修復','\n'.join(changes),parent=win)
            original[0]=text.get('1.0','end-1c');status.set('JSON '+('保存済み' if save else '適用済み'))
        except Exception as e:messagebox.showerror('JSONエラー',str(e))
    b=ttk.Frame(jf);b.grid(row=4,column=0,sticky='w');ttk.Button(b,text='適用（今回の生成に使用）',command=apply_json).pack(side='left');ttk.Button(b,text='適用して保存',command=lambda:apply_json(True)).pack(side='left');chooser.bind('<<ComboboxSelected>>',switch);render_json()
    def preview_prompt():
        try:
            cc,ll,ww=collect();result=ex.preview(cc,ll,cc.get('search_seed'))
            dialog=tk.Toplevel(win);dialog.title('プロンプト確認（抽選例・API送信なし）');dialog.geometry('950x680')
            content=tk.Text(dialog,wrap='word');content.pack(side='left',fill='both',expand=True)
            scroll=ttk.Scrollbar(dialog,command=content.yview);scroll.pack(side='right',fill='y');content.configure(yscrollcommand=scroll.set)
            content.insert('end','Positive Prompt\n'+result['positive_prompt']+'\n\nNegative Prompt\n'+result['negative_prompt']+'\n\n遺伝子・変更履歴\n'+json.dumps({'genes':result['genes'],'prompt_trace':result['prompt_trace']},ensure_ascii=False,indent=2))
            content.configure(state='disabled')
        except Exception as e:messagebox.showerror('確認エラー',str(e))
    ttk.Button(b,text='プロンプト確認（抽選例）',command=preview_prompt).pack(side='left')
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
    def export_pixel():
        item=selected()
        if not item:return
        p,m=item
        pixel_gui.open_dialog(win,p.parent/m['image'],ROOT/'pixel_exports'/p.parent.name,m.get('asset_type','character'))
    ttk.Button(buttons,text='ドット絵変換',command=export_pixel).pack(side='left')
    ttk.Button(buttons,text='更新',command=refresh).pack(side='left');box.bind('<<ListboxSelect>>',show);refresh()
    def launch(evolve=False,dry=False):
        nonlocal running,stop_event
        if running:return
        try:
            if text.get('1.0','end-1c')!=original[0]:raise ValueError('JSONタブの未適用編集を先に適用してください')
            snapshot=collect();a=ex.parser().parse_args([]);a.evolve=evolve;a.dry_run=dry;a.min_rating=int(fields['min_rating'].get());a.mutation=float(fields['mutation'].get())
            if not 1<=a.min_rating<=5 or not 0<=a.mutation<=1:raise ValueError('評価1～5、変異率0～1')
        except Exception as e:messagebox.showerror('設定エラー',str(e));return
        running=True;stop_event=threading.Event();cancel=stop_event;status.set('生成計画を作成中…')
        stop_button.state(['!disabled'])
        for b in run_buttons:b.state(['disabled'])
        def work():
            try:
                folder,plans=ex.plan(a,snapshot,stop_event=cancel);events.put(('progress',f'計画 {len(plans)}枚: {folder.name}'))
                if not dry:ex.old.execute_plans(snapshot[0]['server'],folder,plans,snapshot[0]['timeout_seconds'],stop_event=cancel,on_progress=lambda n,total:events.put(('progress',f'生成完了 {n}/{total}枚')))
                done=sum(m.get('status')=='completed' for m in plans);failed=next((m for m in plans if m.get('status')=='interrupted_or_failed'),None)
                msg=f'途中終了: {done}/{snapshot[0]["count"]}枚保存 | {folder.name}' if cancel.is_set() and not failed else f'計画完了: {len(plans)}枚 | {folder.name}' if dry else f'完了: {done}/{len(plans)}' if done==len(plans) else f'停止: {done}/{len(plans)} | '+(failed.get('error','不明') if failed else '未完了')
            except Exception as e:traceback.print_exc();msg=f'エラー: {type(e).__name__}: {e}'
            events.put(('done',msg))
        threading.Thread(target=work,daemon=True).start()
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
            nonlocal running,stop_event
            picked=lb.curselection()
            if not picked:return
            folder=runs[picked[0]][0];dialog.destroy()
            running=True;stop_event=threading.Event();cancel=stop_event
            stop_button.state(['!disabled'])
            for b in run_buttons:b.state(['disabled'])
            status.set('保存済み計画を読み込み中…')
            def work():
                try:
                    _,plans=resume.run(folder,cancel,lambda n,total:events.put(('progress',f'再開: {n}/{total}枚完了')),ROOT)
                    done=sum(m.get('status')=='completed' for m in plans)
                    failed=next((m.get('error','不明') for m in plans if m.get('status')=='interrupted_or_failed'),None)
                    msg=f'再開結果: {done}/{len(plans)}枚 | {folder.name}'+(' | '+failed if failed else '')
                except Exception as e:traceback.print_exc();msg=f'再開エラー: {type(e).__name__}: {e}'
                events.put(('done',msg))
            threading.Thread(target=work,daemon=True).start()
        ttk.Button(dialog,text='選択した実験を再開',command=start).pack(pady=6)
    def poll():
        nonlocal running
        try:
            while True:
                kind,msg=events.get_nowait()
                if kind=='done' or not (stop_event is not None and stop_event.is_set()):status.set(msg)
                if kind=='done':
                    running=False
                    stop_button.state(['disabled'])
                    for b in run_buttons:b.state(['!disabled'])
                    refresh()
        except queue.Empty:pass
        win.after(200,poll)
    def stop():
        if running and stop_event is not None:
            stop_event.set();stop_button.state(['disabled'])
            status.set('途中終了を要求しました。計画を保存し、実行中の1枚があれば完成後に停止します…')
    bottom=ttk.Frame(win,padding=8);bottom.pack(fill='x');run_buttons=[]
    for label,fn in [('ランダム生成',lambda:launch()),('進化探索',lambda:launch(True)),('Dry-run（計画のみ）',lambda:launch(dry=True))]:
        b=ttk.Button(bottom,text=label,command=fn);b.pack(side='left',padx=3);run_buttons.append(b)
    resume_button=ttk.Button(bottom,text='生成再開',command=resume_dialog);resume_button.pack(side='left',padx=3);run_buttons.append(resume_button)
    stop_button=ttk.Button(bottom,text='途中終了',command=stop);stop_button.pack(side='left',padx=5);stop_button.state(['disabled'])
    ttk.Button(bottom,text='設定を保存',command=save_settings).pack(side='left',padx=5);ttk.Label(win,textvariable=status,wraplength=1050).pack(fill='x',padx=8,pady=4)
    def close():
        if running:
            if messagebox.askyesno('生成中','途中終了を要求しますか？ 現在の1枚の保存後、改めてウィンドウを閉じてください。'):stop()
            return
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);win.after(200,poll)
    if repairs:
        def notify_repairs():
            messagebox.showwarning('候補設定の修復','定義に存在しない選択をメモリ上で修復しました。生成前に確認し、必要なら設定を保存してください。\n\n'+'\n'.join(repairs),parent=win)
        win.after(0,notify_repairs)
    win.mainloop()
