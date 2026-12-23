"""Small separate Tk window. No writes to CharacterExplorer settings."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import threading,queue,json,random
from pathlib import Path
import style_explorer as se
import settings,engine
import style_compare
import style_lab_gui
from paths import ROOT,workflow_path

def gui():
    win=tk.Tk();win.title('Style Explorer v0.5');win.geometry('1200x850')
    config=settings.resolve(ROOT);styles,atoms=se.definitions()
    base=engine.load_json(workflow_path(ROOT,config['workflow']))
    safety=settings.prompt_definition(ROOT,'safety')
    folder=None;rows=[];worker=None;stop=None;events=queue.Queue();buttons=[];running=False
    zoom_label=tk.StringVar(value='100%');views=style_compare.LinkedViews(lambda z:zoom_label.set(str(z)+'%'))
    controls=ttk.Frame(win,padding=6);controls.pack(fill='x')
    ttk.Label(controls,text='Checkpoint: '+base['17']['inputs']['ckpt_name']).grid(row=0,column=0,columnspan=12,sticky='w')
    fields={}
    for i,(key,value) in enumerate([('width',640),('height',768),('steps',18),('cfg',5),('seed',12345),('count',8)]):
        ttk.Label(controls,text=key).grid(row=1,column=i*2)
        v=tk.StringVar(value=str(value));fields[key]=v;ttk.Entry(controls,textvariable=v,width=9).grid(row=1,column=i*2+1)
    ttk.Label(controls,text='共通 positive').grid(row=2,column=0,sticky='w')
    pos=tk.Text(controls,height=2,wrap='word');pos.insert('1.0',se.BASE_POS);pos.grid(row=2,column=1,columnspan=11,sticky='ew')
    ttk.Label(controls,text='共通 negative').grid(row=3,column=0,sticky='w')
    neg=tk.Text(controls,height=2,wrap='word');neg.insert('1.0',se.BASE_NEG);neg.grid(row=3,column=1,columnspan=11,sticky='ew')
    def reset_prompts():
        for widget,value in ((pos,se.BASE_POS),(neg,se.BASE_NEG)):
            widget.delete('1.0','end');widget.insert('1.0',value)
    ttk.Button(controls,text='共通プロンプトを標準に戻す',command=reset_prompts).grid(row=4,column=1,columnspan=11,sticky='w')
    controls.columnconfigure(11,weight=1)
    bar=ttk.Frame(win,padding=6);bar.pack(fill='x')
    status=tk.StringVar(value='既存画風を比較、または組合せを探索');ttk.Label(win,textvariable=status).pack(side='bottom',fill='x')
    panes=ttk.Panedwindow(win,orient='horizontal');panes.pack(fill='both',expand=True)
    left=ttk.Frame(panes,width=250);right=ttk.Frame(panes);panes.add(left,weight=0);panes.add(right,weight=1)
    ttk.Label(left,text='既存画風（複数選択）').pack(anchor='w')
    lb=tk.Listbox(left,selectmode='extended',exportselection=False,width=27);lb.pack(fill='both',expand=True)
    for name in styles:lb.insert('end',name)
    lb.selection_set(0,'end')
    ttk.Button(left,text='全選択',command=lambda:lb.selection_set(0,'end')).pack(fill='x')
    ttk.Label(left,text='保存済みセッション').pack(anchor='w')
    session_var=tk.StringVar();sessions=ttk.Combobox(left,textvariable=session_var,state='readonly');sessions.pack(fill='x')
    canvas=tk.Canvas(right,highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
    sb=ttk.Scrollbar(right,command=canvas.yview);sb.pack(side='right',fill='y');canvas.configure(yscrollcommand=sb.set)
    grid=ttk.Frame(canvas);wid=canvas.create_window((0,0),window=grid,anchor='nw')
    grid.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width))
    for i in range(3):grid.columnconfigure(i,weight=1)
    def opts():
        d={k:(float(v.get()) if k=='cfg' else int(v.get())) for k,v in fields.items()}
        d.update(positive=pos.get('1.0','end-1c'),negative=neg.get('1.0','end-1c'));return d
    def session_list():
        names=sorted((p.name for p in (se.HOME/'sessions').glob('*') if (p/'session.json').is_file()),reverse=True)
        sessions.configure(values=names)
    def export(m):
        name=simpledialog.askstring('画風名','render_style.json 用の名前',initialvalue=m['variant_label'],parent=win)
        if name is None:return
        try:
            data=se.export_rule(name,m['style_rule']);text=json.dumps(data,ensure_ascii=False,indent=2)
            win.clipboard_clear();win.clipboard_append(text)
            target=se.HOME/'exports'/(folder.name+'_'+Path(m['image']).stem+'.json')
            engine.save_json(target,data);status.set('JSONをコピー・保存: '+str(target))
        except Exception as e:messagebox.showerror('保存エラー',str(e))
    def rate(m,v):
        m['rating']=int(v);engine.save_json(folder/(Path(m['image']).stem+'.json'),m)
    def details(m):
        messagebox.showinfo('画風定義',json.dumps(m['style_rule'],ensure_ascii=False,indent=2),parent=win)
    def refresh():
        nonlocal rows
        if folder is None:return
        _,rows=se.load_session(folder)
        for child in grid.winfo_children():child.destroy()
        views.clear()
        for i,m in enumerate(rows):
            card=ttk.LabelFrame(grid,text=m['image']+' '+m['variant_label'],padding=4);card.grid(row=i//3,column=i%3,sticky='nsew',padx=4,pady=4)
            path=folder/m['image']
            if m.get('status')=='completed' and path.is_file():
                try:
                    pane=style_compare.Pane(card,path,m['image'],views.changed,compact=True)
                    pane.pack(fill='x');views.add(pane)
                except (OSError,ValueError) as exc:
                    ttk.Label(card,text='画像読込エラー: '+str(exc),wraplength=240).pack()
                v=tk.StringVar(value=str(m.get('rating') or 0));rating=ttk.Combobox(card,textvariable=v,values=['0','1','2','3','4','5'],state='readonly',width=5);rating.pack()
                rating.bind('<<ComboboxSelected>>',lambda e,m=m,v=v:rate(m,v.get()))
                ttk.Button(card,text='JSON出力・コピー',command=lambda m=m:export(m)).pack(fill='x')
                ttk.Button(card,text='画風詳細',command=lambda m=m:details(m)).pack(fill='x')
            else:ttk.Label(card,text=m['status']).pack()
    def open_session():
        nonlocal folder
        if running or not session_var.get():return
        views.reset();folder=se.HOME/'sessions'/session_var.get()
        s,_=se.load_session(folder)
        for k,v in fields.items():
            if k in s['options']:v.set(str(s['options'][k]))
        for widget,k in ((pos,'positive'),(neg,'negative')):
            widget.delete('1.0','end');widget.insert('1.0',s['options'][k])
        refresh()
    ttk.Button(left,text='開く',command=open_session).pack(fill='x')
    def launch(mode):
        nonlocal folder,worker,stop,running
        if running:return
        try:
            o=opts()
            if mode=='existing':
                choices=[(lb.get(i),styles[lb.get(i)],{}) for i in lb.curselection()]
            else:
                parents=sorted([m for m in rows if m.get('status')=='completed' and (m.get('rating') or 0)>=4 and m.get('style_genes')],key=lambda m:m['rating'],reverse=True) if mode=='evolve' else []
                if mode=='evolve' and not parents:raise ValueError('組合せ候補を4〜5点で評価してください')
                choices=se.candidates(styles,atoms,o['count'],random.randrange(2**32),parents)
            folder,plans=se.plan(config,base,o,choices,safety)
        except Exception as e:messagebox.showerror('設定エラー',str(e));return
        views.reset();target=folder;stop=threading.Event();cancel=stop;running=True
        for b in buttons:b.state(['disabled'])
        refresh();status.set('生成開始')
        def work():
            try:
                done=engine.execute_plans(config['server'],target,plans,config['timeout_seconds'],stop_event=cancel,on_progress=lambda n,t:events.put(('progress',f'{n}/{t}枚')),prevent_idle_sleep=config.get('prevent_idle_sleep',True),gpu_config=config.get('gpu_cooling'),on_gpu=lambda msg:events.put(('status',msg)))
                msg=f'終了: {len(done)}/{len(plans)}枚'
            except Exception as e:msg=str(e)
            events.put(('done',msg))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    for label,mode in [('既存画風比較','existing'),('組合せ探索','random'),('高評価から次世代','evolve')]:
        b=ttk.Button(bar,text=label,command=lambda mode=mode:launch(mode));b.pack(side='left',padx=3);buttons.append(b)
    lab_window=[None]
    def manual_lab():
        if running or lab_window[0] is not None:return
        try:
            def closed():
                lab_window[0]=None
                for b in buttons:b.state(['!disabled'])
                session_list()
            lab_window[0]=style_lab_gui.open_lab(win,config,base,opts(),styles,safety,closed)
            for b in buttons:b.state(['disabled'])
        except Exception as exc:messagebox.showerror('手動比較編集',str(exc),parent=win)
    manual_button=ttk.Button(bar,text='手動比較編集',command=manual_lab);manual_button.pack(side='left');buttons.append(manual_button)
    ttk.Button(bar,text='停止',command=lambda:stop.set() if stop else None).pack(side='left')
    ttk.Label(bar,text='全画像連動').pack(side='left',padx=(8,2))
    for label,fn in [('−',lambda:views.adjust(-1)),('+',lambda:views.adjust(1)),('全体',views.reset)]:
        ttk.Button(bar,text=label,command=fn,width=4).pack(side='left')
    ttk.Label(bar,textvariable=zoom_label,width=7).pack(side='left')
    ttk.Label(right,text='画像上のホイールで拡大縮小・左ドラッグで移動（全画像連動）').pack(side='top',before=canvas,fill='x')
    def poll():
        nonlocal running
        try:
            while True:
                kind,msg=events.get_nowait();status.set(msg)
                if kind in ('progress','done'):refresh()
                if kind=='done':
                    running=False
                    for b in buttons:b.state(['!disabled'])
                    session_list()
        except queue.Empty:pass
        win.after(200,poll)
    def close():
        if lab_window[0] is not None:
            messagebox.showinfo('終了','先に手動比較編集を閉じてください',parent=win);return
        if stop:stop.set()
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);session_list();win.after(200,poll);win.mainloop()
    if worker and worker.is_alive():worker.join()
