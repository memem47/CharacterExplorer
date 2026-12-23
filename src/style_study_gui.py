"""Separate generation and blind-review window."""
import tkinter as tk
from tkinter import ttk,messagebox
import threading,queue,copy
import settings,engine,gpu_cooling
import style_study as st
import style_compare

def open_study(parent,config,base,opts,styles,safety,on_close):
    win=tk.Toplevel(parent);win.title('Style Explorer — ブラインド画風探索');win.geometry('1200x850')
    styles=st.styles_for_study(styles)
    def current_styles():
        return st.styles_for_study(settings.prompt_definition(st.se.ROOT,'render_style'))
    config=copy.deepcopy(config);gc=gpu_cooling.settings(config.get('gpu_cooling'));gc['enabled']=True
    config['gpu_cooling']=gc
    busy=False;stop=None;folder=None;generation_folder=None;state=None;items={};events=queue.Queue()
    bar=ttk.Frame(win,padding=5);bar.pack(fill='x')
    count=tk.StringVar(value='10');seed=tk.StringVar(value=str(opts['seed']))
    for label,var in [('各画風枚数',count),('開始Seed',seed)]:
        ttk.Label(bar,text=label).pack(side='left');ttk.Entry(bar,textvariable=var,width=8).pack(side='left')
    status=tk.StringVar(value=f'{len(styles)}画風 / 全身・正面立ち / GPU冷却ON')
    generation_status=tk.StringVar(value='生成待機')
    ttk.Label(win,textvariable=status).pack(side='bottom',fill='x')
    ttk.Label(win,textvariable=generation_status).pack(side='bottom',fill='x')
    sessions=ttk.Combobox(win,state='readonly');sessions.pack(fill='x')
    def refresh_sessions():
        sessions.configure(values=sorted([p.name for p in st.HOME.glob('*') if (p/'study.json').is_file()],reverse=True))
    refresh_sessions()
    body=ttk.Frame(win);body.pack(fill='both',expand=True)
    hosts=[ttk.Frame(body),ttk.Frame(body)]
    for host in hosts:host.pack(side='left',fill='both',expand=True)
    views=style_compare.LinkedViews()
    actions=ttk.Frame(win);actions.pack(fill='x')
    def show():
        views.clear()
        for host in hosts:
            for child in host.winfo_children():child.destroy()
        i=len(state['votes'])
        if i>=len(state['pairs']):
            status.set('完成画像の比較済み：追加画像を待機' if busy and folder==generation_folder else '比較終了：レポート出力');return
        pair=state['pairs'][i]
        for j,name in enumerate(pair):
            pane=style_compare.Pane(hosts[j],folder/name,'左' if j==0 else '右',views.changed)
            pane.pack(fill='both',expand=True);views.add(pane)
        status.set(f'比較 {i+1}/{len(state["pairs"])} | 画風名は非表示')
    def vote(result):
        if state is None or len(state['votes'])>=len(state['pairs']):return
        state['votes'].append(result);engine.save_json(folder/'votes.json',state);show()
    def undo():
        if state and state['votes']:
            state['votes'].pop();engine.save_json(folder/'votes.json',state);show()
    def load():
        nonlocal folder,state,items
        if not sessions.get():return
        try:
            folder=st.HOME/sessions.get()
            items={m['image']:m for m in st.complete(folder)}
            p=folder/'votes.json'
            old=settings.read(p) if p.exists() else dict(pairs=[],votes=[])
            state=st.extend_pairs(old,list(items.values()))
            engine.save_json(p,state);show()
        except Exception as exc:messagebox.showerror('読込',str(exc),parent=win)
    def update_live():
        nonlocal items,state
        if state is None or folder!=generation_folder:return
        latest={m['image']:m for m in st.complete(folder)}
        if latest.keys()==items.keys():return
        waiting=len(state['votes'])>=len(state['pairs'])
        updated=st.extend_pairs(state,list(latest.values()))
        engine.save_json(folder/'votes.json',updated)
        items=latest;state=updated
        if waiting:show()
        else:status.set(f'比較 {len(state["votes"])+1}/{len(state["pairs"])} | 画風名は非表示')
    def export():
        if state is None:return
        st.report(folder,state);messagebox.showinfo('レポート',str(folder/'report.json'),parent=win)
    def generate():
        nonlocal busy,stop,generation_folder
        if busy:return
        try:
            styles=current_styles()
            n=int(count.get());o={**opts,'seed':int(seed.get()),'positive':st.POS,'negative':st.NEG}
            total=len(styles)*n
            st.seeds(o['seed'],n)
            if not messagebox.askyesno('一括生成',f'{len(styles)}画風 × {n}枚 = {total}枚を生成します。GPU冷却を有効にします。本体と同時生成しないでください。',parent=win):return
            generation_folder,plans=st.create(config,base,o,styles,safety,n)
        except Exception as exc:messagebox.showerror('設定',str(exc),parent=win);return
        start_worker(generation_folder,plans)
    def generate_missing():
        if busy or not sessions.get():return
        target=st.HOME/sessions.get()
        if not messagebox.askyesno('不足分追加生成','選択Studyの元のSeed・生成条件を使用し、不足画像と新規・改訂画風を追加しますか？',parent=win):return
        start_worker(target,None)
    def start_worker(target,plans):
        nonlocal generation_folder,busy,stop
        generation_folder=target;busy=True;stop=threading.Event();cancel=stop
        refresh_sessions();sessions.set(target.name)
        generation_status.set('不足分確認中' if plans is None else f'生成開始 0/{len(plans)}枚')
        def work():
            try:
                from power import prevent_sleep
                with prevent_sleep(True),engine.run_lock(target):
                    batch=st.append_missing(target,config,base,current_styles(),settings.prompt_definition(st.se.ROOT,'safety')) if plans is None else plans
                    if batch:
                        events.put(('progress',f'追加対象 {len(batch)}枚'))
                        done=engine._execute_plans(config['server'],target,batch,config['timeout_seconds'],stop_event=cancel,gpu_config=gc,on_progress=lambda a,b:events.put(('progress',f'生成 {a}/{b}枚')),on_gpu=lambda msg:events.put(('status',msg)))
                        events.put(('done',f'{len(done)}/{len(batch)}枚 完了'))
                    else:events.put(('done','不足画像なし'))
            except Exception as exc:events.put(('done',str(exc)))
        threading.Thread(target=work,daemon=False).start()
    def poll():
        nonlocal busy
        try:
            while True:
                kind,msg=events.get_nowait();generation_status.set(msg)
                if kind=='done':
                    busy=False;refresh_sessions()
                if kind in ('progress','done'):
                    try:update_live()
                    except (OSError,ValueError,KeyError) as exc:generation_status.set('比較候補更新エラー: '+str(exc))
        except queue.Empty:pass
        win.after(150,poll)
    def close():
        if busy:
            stop.set();generation_status.set('停止処理中。終了後に閉じてください');return
        win.destroy();on_close()
    for label,fn in [('全画風一括生成',generate),('不足分を追加生成',generate_missing),('停止',lambda:stop.set() if stop else None),('保存済み比較開始',load),('レポート出力',export),('閉じる',close)]:
        ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
    for label,fn in [('左が好き',lambda:vote('left')),('同点',lambda:vote('draw')),('右が好き',lambda:vote('right')),('保留',lambda:vote('skip')),('前の比較',undo),('全体表示',views.reset)]:
        ttk.Button(actions,text=label,command=fn).pack(side='left',expand=True,fill='x')
    win.protocol('WM_DELETE_WINDOW',close);win.after(150,poll)
    return win
