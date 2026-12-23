"""Small separate Tk window. No writes to CharacterExplorer settings."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import threading,queue,json,random
from pathlib import Path
import style_explorer as se
import settings,engine
import style_compare
from paths import ROOT,workflow_path

def gui():
    from PIL import Image,ImageTk
    win=tk.Tk();win.title('Style Explorer v0.2');win.geometry('1200x850')
    config=settings.resolve(ROOT);styles,atoms=se.definitions()
    base=engine.load_json(workflow_path(ROOT,config['workflow']))
    safety=settings.prompt_definition(ROOT,'safety')
    folder=None;rows=[];worker=None;stop=None;events=queue.Queue();photos=[];buttons=[];running=False
    selected=[];selection_labels={};compare_count=tk.StringVar(value='比較 0/2')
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
    def update_selection():
        compare_count.set(f'比較 {len(selected)}/2')
        compare_button.state(['!disabled'] if len(selected)==2 else ['disabled'])
        for name,label in selection_labels.items():
            label.configure(text=f'比較 {selected.index(name)+1}' if name in selected else '比較に選択')
    def toggle_select(name):
        if name in selected:selected.remove(name)
        elif len(selected)<2:selected.append(name)
        else:
            status.set('比較は2枚までです。選択済み画像を解除してください');return
        update_selection()
    def compare():
        if folder is None or len(selected)!=2:return
        try:
            by_name={m['image']:m for m in rows}
            style_compare.open_compare(win,[(folder/name,name+' '+by_name[name]['variant_label']) for name in selected])
        except Exception as e:messagebox.showerror('比較エラー',str(e),parent=win)
    def refresh():
        nonlocal rows
        if folder is None:return
        _,rows=se.load_session(folder)
        for child in grid.winfo_children():child.destroy()
        photos.clear();selection_labels.clear()
        available={m['image'] for m in rows if m.get('status')=='completed' and (folder/m['image']).is_file()}
        selected[:]=[name for name in selected if name in available]
        for i,m in enumerate(rows):
            card=ttk.LabelFrame(grid,text=m['image']+' '+m['variant_label'],padding=4);card.grid(row=i//3,column=i%3,sticky='nsew',padx=4,pady=4)
            path=folder/m['image']
            if path.is_file():
                with Image.open(path) as im:
                    im.thumbnail((270,300));photo=ImageTk.PhotoImage(im.copy())
                photos.append(photo);thumb=ttk.Label(card,image=photo,cursor='hand2');thumb.pack()
                thumb.bind('<Button-1>',lambda e,name=m['image']:toggle_select(name))
                pick=ttk.Button(card,text='比較に選択',command=lambda name=m['image']:toggle_select(name));pick.pack(fill='x');selection_labels[m['image']]=pick
                v=tk.StringVar(value=str(m.get('rating') or 0));rating=ttk.Combobox(card,textvariable=v,values=['0','1','2','3','4','5'],state='readonly',width=5);rating.pack()
                rating.bind('<<ComboboxSelected>>',lambda e,m=m,v=v:rate(m,v.get()))
                ttk.Button(card,text='JSON出力・コピー',command=lambda m=m:export(m)).pack(fill='x')
                ttk.Button(card,text='画風詳細',command=lambda m=m:details(m)).pack(fill='x')
            else:ttk.Label(card,text=m['status']).pack()
        update_selection()
    def open_session():
        nonlocal folder
        if running or not session_var.get():return
        selected.clear();folder=se.HOME/'sessions'/session_var.get()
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
        selected.clear();target=folder;stop=threading.Event();cancel=stop;running=True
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
    ttk.Button(bar,text='停止',command=lambda:stop.set() if stop else None).pack(side='left')
    compare_button=ttk.Button(bar,text='2枚比較',command=compare);compare_button.pack(side='left',padx=6);compare_button.state(['disabled'])
    ttk.Label(bar,textvariable=compare_count).pack(side='left')
    def clear_selection():
        selected.clear();update_selection()
    ttk.Button(bar,text='比較選択解除',command=clear_selection).pack(side='left',padx=3)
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
        if stop:stop.set()
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);session_list();win.after(200,poll);win.mainloop()
    if worker and worker.is_alive():worker.join()
