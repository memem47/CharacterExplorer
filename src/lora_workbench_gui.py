"""Review imported/local groups and launch a local training process."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from pathlib import Path
import threading,queue
import lora_ai_results as ar
import lora_local_classifier as lc
import lora_train as train
import lora_dataset as ds
from lora_review_gui import ZoomPan

def open_window(parent,root,character,trigger):
    if not character:messagebox.showinfo('LoRA','キャラを選択してください',parent=parent);return
    win=tk.Toplevel(parent);win.title('LoRA分類・学習 — '+character);win.geometry('1200x780')
    book=ttk.Notebook(win);book.pack(fill='both',expand=True)
    review=ttk.Frame(book,padding=6);book.add(review,text='分類結果')
    training=ttk.Frame(book,padding=8);book.add(training,text='LoRA学習')
    data={};rows=[];shown=[];status=tk.StringVar(master=win,value='JSONを読み込んでください')
    top=ttk.Frame(review);top.pack(fill='x')
    group=tk.StringVar(master=win,value='すべて')
    combo=ttk.Combobox(top,textvariable=group,state='readonly',width=24);combo.pack(side='left')
    ttk.Label(review,textvariable=status).pack(anchor='w')
    pan=ttk.Panedwindow(review,orient='horizontal');pan.pack(fill='both',expand=True)
    left=ttk.Frame(pan);pan.add(left,weight=0)
    lst=tk.Listbox(left,width=35,exportselection=False);lst.pack(side='left',fill='both',expand=True)
    scroll=ttk.Scrollbar(left,command=lst.yview);scroll.pack(side='right',fill='y');lst.configure(yscrollcommand=scroll.set)
    right=ttk.Frame(pan);pan.add(right,weight=1)
    note=tk.StringVar(master=win);ttk.Label(right,textvariable=note,wraplength=700).pack(fill='x')
    view=ZoomPan(right);view.pack(fill='both',expand=True)
    def draw():
        shown[:]=[r for r in rows if group.get()=='すべて' or (r.get('group_id') or '未分類')==group.get()]
        lst.delete(0,'end')
        for r in shown:lst.insert('end',r['id']+' / '+str(r.get('group_id') or '未分類')+(' ★推奨' if r['recommended'] else ''))
        status.set(f'全 {len(rows)}枚 / 表示 {len(shown)}枚 / 採用 {len(ds.load_selection(character,root))}枚')
        if shown:lst.selection_set(0);show()
        else:view.set_image(None);note.set('')
    def show(event=None):
        idx=lst.curselection()
        if not idx:return
        r=shown[idx[0]];view.set_image(r['image'])
        note.set(r['id']+' / '+str(r.get('reason') or '')+' / '+str(r.get('corrected_caption') or ''))
    lst.bind('<<ListboxSelect>>',show);combo.bind('<<ComboboxSelected>>',lambda e:draw())
    def load(path):
        try:
            result=ar.read(path);resolved=ar.resolve(result,character,root)
            data.clear();data.update(result);rows[:]=resolved
            combo.configure(values=['すべて']+[g['id'] for g in result['groups']]+['未分類'])
            group.set('すべて');draw()
        except Exception as exc:messagebox.showerror('分類結果',str(exc),parent=win)
    def import_result():
        path=filedialog.askopenfilename(parent=win,filetypes=[('JSON','*.json')])
        if path:load(path)
    def adopt(recommended):
        if group.get() in ('すべて','未分類'):messagebox.showinfo('採用','一つのグループを選択してください',parent=win);return
        selected=[r for r in shown if not recommended or r['recommended']]
        if not selected:return
        if not messagebox.askyesno('採用',f'{len(selected)}枚を採用し、現在の採用状態を置き換えますか？',parent=win):return
        try:
            verified=ar.resolve(data,character,root);keys={r['id'] for r in selected}
            ar.adopt(character,[r for r in verified if r['id'] in keys],root,replace=True);draw()
        except Exception as exc:messagebox.showerror('採用',str(exc),parent=win)
    for label,fn in [('評価JSON読込',import_result),('グループ全採用',lambda:adopt(False)),('推奨のみ採用',lambda:adopt(True))]:
        ttk.Button(top,text=label,command=fn).pack(side='left')
    local=ttk.Frame(review);local.pack(fill='x')
    threshold=tk.StringVar(master=win,value='0.80');ttk.Label(local,text='DINOv2 cosine閾値').pack(side='left');ttk.Entry(local,textvariable=threshold,width=7).pack(side='left')
    running=[False];proc=[None]
    def classify():
        if running[0]:return
        path=filedialog.askdirectory(parent=win,title='DINOv2ローカルモデルフォルダ')
        if not path:return
        try:value=float(threshold.get())
        except ValueError:messagebox.showerror('閾値','数値を指定してください',parent=win);return
        running[0]=True;class_button.configure(state='disabled');events=queue.Queue()
        def work():
            try:events.put(('done',lc.classify(character,path,root,value,lambda n,t:events.put(('progress',f'{n}/{t}')))))
            except Exception as exc:events.put(('error',str(exc)))
        def poll():
            try:
                while True:
                    kind,val=events.get_nowait()
                    if kind=='progress':status.set('ローカル分類 '+val)
                    else:
                        running[0]=False;class_button.configure(state='normal')
                        if kind=='done':load(val)
                        else:messagebox.showerror('ローカル分類',val,parent=win)
                        return
            except queue.Empty:win.after(200,poll)
        threading.Thread(target=work,daemon=True).start();win.after(200,poll)
    class_button=ttk.Button(local,text='ローカルAI分類（CPU）',command=classify);class_button.pack(side='left')
    ttk.Label(local,text='全画像類似度による仮分類。品質・本人同一性は要目視。').pack(side='left')
    fields={}
    for label,key,default,kind in [('学習環境 Python','python','','file'),('sd-scriptsフォルダ','trainer','','dir'),('SDXL checkpoint','checkpoint','','file'),('ステップ','steps','300',''),('rank','rank','16',''),('解像度','resolution','768','')]:
        line=ttk.Frame(training);line.pack(fill='x',pady=3)
        ttk.Label(line,text=label,width=24).pack(side='left');v=tk.StringVar(master=win,value=default);fields[key]=v
        ttk.Entry(line,textvariable=v).pack(side='left',fill='x',expand=True)
        if kind:
            def browse(v=v,kind=kind):
                p=filedialog.askdirectory(parent=win) if kind=='dir' else filedialog.askopenfilename(parent=win)
                if p:v.set(p)
            ttk.Button(line,text='参照',command=browse).pack(side='left')
    train_status=tk.StringVar(master=win,value='学習前にComfyUIを停止してください')
    ttk.Label(training,textvariable=train_status,wraplength=1000).pack(anchor='w')
    log=tk.Text(training,height=16,wrap='none');log.pack(fill='both',expand=True)
    def launch():
        if proc[0] is not None and proc[0].poll() is None:return
        if not messagebox.askyesno('学習開始','採用済み画像を通常PNGで出力し、外部学習環境で学習します。ComfyUIを停止し、同一checkpointであることを確認しましたか？',parent=win):return
        try:
            job,spec=train.prepare(character,trigger,fields['python'].get(),fields['trainer'].get(),fields['checkpoint'].get(),root,steps=int(fields['steps'].get()),rank=int(fields['rank'].get()),resolution=int(fields['resolution'].get()))
            proc[0]=train.start(job,spec);train_status.set(str(job));win.grab_set()
        except Exception as exc:messagebox.showerror('学習',str(exc),parent=win);return
        def poll():
            path=job/'training.log'
            with path.open('rb') as f:
                f.seek(max(0,path.stat().st_size-16000));text=f.read().decode('utf-8',errors='replace')
            log.delete('1.0','end');log.insert('1.0',text);log.see('end')
            code=proc[0].poll()
            if code is None:win.after(1000,poll)
            else:
                win.grab_release();train_status.set(f'終了コード {code} / {job} / 重み: '+', '.join(p.name for p in job.glob('*.safetensors')))
        win.after(500,poll)
    def stop():
        if proc[0] is not None and proc[0].poll() is None:proc[0].terminate()
    ttk.Button(training,text='採用画像で学習開始',command=launch).pack(side='left')
    ttk.Button(training,text='学習停止',command=stop).pack(side='left')
    def close():
        if running[0]:messagebox.showinfo('処理中','ローカル分類完了後に閉じてください',parent=win);return
        if proc[0] is not None and proc[0].poll() is None:messagebox.showinfo('処理中','学習停止後に閉じてください',parent=win);return
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close)
