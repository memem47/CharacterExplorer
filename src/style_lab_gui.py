"""Side-by-side manual style editor, using the existing generation engine."""
import copy,json,queue,threading
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from pathlib import Path
import style_explorer as se
import style_lab as lab
import style_compare
import style_study_gui
import engine

def open_lab(parent,config,base,opts,styles,safety,on_close):
    config,base,opts,styles,safety=copy.deepcopy((config,base,opts,styles,safety))
    win=tk.Toplevel(parent) if parent is not None else tk.Tk()
    win.title('Style Explorer v0.5.4 — 手動比較編集');win.geometry('1200x900')
    if parent is not None:win.transient(parent)
    status=tk.StringVar(value='編集用・参照用を選択して比較生成')
    history=lab.History();events=queue.Queue();worker=None;stop=None;busy=False;closing=False
    reference=None;edit_entry=None
    views=style_compare.LinkedViews()
    settings_frame=ttk.LabelFrame(win,text='共通生成条件',padding=4);settings_frame.pack(fill='x')
    ttk.Label(settings_frame,text='Checkpoint: '+base['17']['inputs']['ckpt_name']).grid(row=0,column=0,columnspan=10,sticky='w')
    option_vars={};option_widgets=[]
    for i,k in enumerate(('width','height','steps','cfg','seed')):
        ttk.Label(settings_frame,text=k).grid(row=1,column=2*i)
        v=tk.StringVar(value=str(opts[k]));option_vars[k]=v
        w=ttk.Entry(settings_frame,textvariable=v,width=9);w.grid(row=1,column=2*i+1,sticky='w');option_widgets.append(w)
    common={}
    for i,k in enumerate(('positive','negative'),2):
        ttk.Label(settings_frame,text='共通 '+k).grid(row=i,column=0,sticky='w')
        t=tk.Text(settings_frame,height=3,wrap='word');t.insert('1.0',opts[k]);t.grid(row=i,column=1,columnspan=9,sticky='ew');common[k]=t;option_widgets.append(t)
    settings_frame.columnconfigure(9,weight=1)
    def reset_common():
        if busy:return
        for k,v in (('positive',se.BASE_POS),('negative',se.BASE_NEG)):
            common[k].delete('1.0','end');common[k].insert('1.0',v)
    reset_button=ttk.Button(settings_frame,text='標準プロンプトに戻す',command=reset_common);reset_button.grid(row=4,column=1,columnspan=9,sticky='w')
    bar=ttk.Frame(win,padding=5);bar.pack(fill='x')
    buttons=[]
    def button(label,fn):
        b=ttk.Button(bar,text=label,command=fn);b.pack(side='left',padx=2);buttons.append(b);return b
    ttk.Label(win,textvariable=status).pack(side='bottom',fill='x')
    body=ttk.Panedwindow(win,orient='horizontal');body.pack(fill='both',expand=True)
    sides={};selectors={};texts={};images={}
    for key,title in [('edit','編集用'),('ref','参照用')]:
        side=ttk.LabelFrame(body,text=title,padding=5);body.add(side,weight=1);sides[key]=side
        var=tk.StringVar(value=list(styles)[0 if key=='edit' else min(1,len(styles)-1)])
        selectors[key]=var
        cb=ttk.Combobox(side,textvariable=var,values=list(styles),state='readonly');cb.pack(fill='x');buttons.append(cb)
        image=ttk.Frame(side,height=300);image.pack(fill='both',expand=True);images[key]=image
        fields={}
        for field in se.FIELDS:
            ttk.Label(side,text=field).pack(anchor='w')
            t=tk.Text(side,height=3,wrap='word',undo=True);t.pack(fill='x');fields[field]=t
        texts[key]=fields
        cb.bind('<<ComboboxSelected>>',lambda e,k=key:load_preset(k))
    diff=tk.Text(win,height=5,wrap='word',state='disabled');diff.pack(fill='x',padx=5,pady=3)
    def read_rule(key):
        return lab.rule_from_text({k:t.get('1.0','end-1c') for k,t in texts[key].items()})
    def put_rule(key,rule):
        for k,t in texts[key].items():
            t.configure(state='normal');t.delete('1.0','end');t.insert('1.0',', '.join(rule.get(k,[])))
            if key=='ref':t.configure(state='disabled')
    def update_diff():
        d=lab.difference(read_rule('edit'),read_rule('ref'))
        value='\n'.join(k+' | 編集のみ: '+', '.join(v['edit_only'])+' | 参照のみ: '+', '.join(v['reference_only']) for k,v in d.items())
        diff.configure(state='normal');diff.delete('1.0','end');diff.insert('1.0',value);diff.configure(state='disabled')
    def render():
        views.clear()
        for key,entry in [('edit',edit_entry),('ref',reference)]:
            for child in images[key].winfo_children():child.destroy()
            if entry:
                pane=style_compare.Pane(images[key],Path(entry['path']),key,views.changed)
                pane.pack(fill='both',expand=True);views.add(pane)
            else:ttk.Label(images[key],text='未生成').pack(expand=True)
        update_diff()
    def get_options():
        return {**opts,**{k:float(v.get()) if k=='cfg' else int(v.get()) for k,v in option_vars.items()},**{k:t.get('1.0','end-1c') for k,t in common.items()}}
    def load_cached(key):
        nonlocal edit_entry,reference
        try:
            current=get_options();rule=read_rule(key)
            entry=se.find_existing(config,base,current,[(key,rule,{})],safety).get(key)
        except (ValueError,OSError,KeyError,TypeError):entry=None
        if key=='edit':
            edit_entry=history.add(entry) if entry and entry!=history.current() else entry
        else:reference=entry
        return bool(entry)
    def load_preset(key):
        nonlocal edit_entry,reference
        if busy:return
        put_rule(key,styles[selectors[key].get()])
        hit=load_cached(key)
        render();status.set('作成済み画像を読込' if hit else '同一条件の画像なし：生成してください')
    def navigate(delta):
        nonlocal edit_entry
        if busy:return
        entry=history.move(delta)
        if entry:
            edit_entry=entry;put_rule('edit',entry['rule'])
            for k,v in option_vars.items():v.set(str(entry['options'][k]))
            for k,t in common.items():t.delete('1.0','end');t.insert('1.0',entry['options'][k])
            render();status.set(f'編集履歴 {history.index+1}/{len(history.entries)}')
    def export():
        if busy or not edit_entry:return
        if read_rule('edit')!=edit_entry['rule']:
            messagebox.showinfo('JSON出力','変更後の画像を生成してから出力してください',parent=win);return
        name=simpledialog.askstring('画風名','render_style.json 用の名前',parent=win)
        if not name:return
        data=se.export_rule(name,edit_entry['rule'])
        target=se.HOME/'exports'/(Path(edit_entry['path']).parent.name+'_manual.json')
        engine.save_json(target,data);win.clipboard_clear();win.clipboard_append(json.dumps(data,ensure_ascii=False,indent=2));status.set('保存・コピー: '+str(target))
    def generate(both):
        nonlocal worker,stop,busy
        if busy:return
        try:
            rules=[('edit',read_rule('edit'),{})]
            if both:rules.append(('ref',read_rule('ref'),{}))
            current_opts=get_options()
            if not both and reference is not None and reference.get('options')!=current_opts:
                raise ValueError('共通条件を変更した場合は両方を比較生成してください')
            cached=se.find_existing(config,base,current_opts,rules,safety)
            missing=[item for item in rules if item[0] not in cached]
            folder,plans=se.plan(config,base,current_opts,missing,safety) if missing else (None,[])
        except Exception as exc:messagebox.showerror('生成設定',str(exc),parent=win);return
        busy=True;stop=threading.Event();cancel=stop
        for b in buttons:b.state(['disabled'])
        reset_button.state(['disabled'])
        for w in option_widgets:w.configure(state='disabled')
        for t in texts['edit'].values():t.configure(state='disabled')
        status.set(f'作成済み {len(cached)}枚 / 新規生成 {len(plans)}枚')
        if cached:events.put(('cached',list(cached.items())))
        if not plans:events.put(('done',[]));return
        def work():
            try:
                done=engine.execute_plans(config['server'],folder,plans,config['timeout_seconds'],stop_event=cancel,prevent_idle_sleep=config.get('prevent_idle_sleep',True),gpu_config=config.get('gpu_cooling'),on_gpu=lambda msg:events.put(('status',msg)))
                events.put(('done',[(m['variant_label'],{'path':str(folder/m['image']),'rule':m['style_rule'],'options':copy.deepcopy(current_opts)}) for m in done]))
            except Exception as exc:events.put(('error',str(exc)))
        worker=threading.Thread(target=work,daemon=False);worker.start()
    study_window=[None]
    def study():
        if busy or study_window[0] is not None:return
        try:
            def closed():
                study_window[0]=None
                for b in buttons:b.state(['!disabled'])
            study_window[0]=style_study_gui.open_study(win,config,base,get_options(),styles,safety,closed)
            for b in buttons:b.state(['disabled'])
        except Exception as exc:messagebox.showerror('画風探索',str(exc),parent=win)
    def close():
        nonlocal closing
        if study_window[0] is not None:return
        if busy:
            closing=True;stop.set();status.set('送信済み画像の保存後に終了');return
        win.destroy();on_close()
    def poll():
        nonlocal busy,edit_entry,reference
        try:
            while True:
                kind,data=events.get_nowait()
                if kind=='status':status.set(data);continue
                if kind=='cached':
                    for key,entry in data:
                        if key=='edit':edit_entry=history.add(entry) if entry!=history.current() else entry
                        else:reference=entry
                    render();continue
                busy=False
                for b in buttons:b.state(['!disabled'])
                reset_button.state(['!disabled'])
                for w in option_widgets:w.configure(state='normal')
                for t in texts['edit'].values():t.configure(state='normal')
                if kind=='error':status.set(data)
                else:
                    for key,entry in data:
                        if key=='edit':edit_entry=history.add(entry);put_rule('edit',entry['rule'])
                        else:reference=entry
                    render();status.set(f'読込・生成終了 | 編集履歴 {history.index+1}/{len(history.entries)}')
                if closing:close();return
        except queue.Empty:pass
        win.after(150,poll)
    button('両方を比較生成',lambda:generate(True))
    button('編集用を生成',lambda:generate(False))
    button('← 戻る',lambda:navigate(-1));button('進む →',lambda:navigate(1))
    button('一括生成・ブラインド比較',study)
    button('差分更新',update_diff);button('JSON出力',export)
    ttk.Button(bar,text='停止',command=lambda:stop.set() if stop else None).pack(side='left')
    ttk.Button(bar,text='全体表示',command=views.reset).pack(side='left')
    ttk.Button(bar,text='閉じる',command=close).pack(side='right')
    for k in ('edit','ref'):put_rule(k,styles[selectors[k].get()])
    for t in texts['edit'].values():t.bind('<KeyRelease>',lambda e:update_diff())
    load_cached('edit');load_cached('ref');render()
    if edit_entry or reference:status.set('作成済み画像を読込済み')
    win.protocol('WM_DELETE_WINDOW',close);win.after(150,poll)
    return win


def gui():
    import settings
    from paths import ROOT,workflow_path
    config=settings.resolve(ROOT)
    styles,_=se.definitions()
    base=engine.load_json(workflow_path(ROOT,config['workflow']))
    safety=settings.prompt_definition(ROOT,'safety')
    opts=dict(width=832,height=1216,steps=28,cfg=5.0,seed=12345,count=2,positive=se.BASE_POS,negative=se.BASE_NEG)
    win=open_lab(None,config,base,opts,styles,safety,lambda:None)
    win.mainloop()
