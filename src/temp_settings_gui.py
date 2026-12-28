"""Shared temp settings and verified historical cleanup."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,queue
from pathlib import Path
import settings,temp_cleanup,engine

def panel(parent,root,busy=lambda:False,on_save=lambda c:None):
    root=Path(root)
    c=settings.resolve(root)
    enabled=tk.BooleanVar(value=c.get('delete_comfy_temp',True))
    output=tk.BooleanVar(value=c.get('save_comfy_output',False))
    directory=tk.StringVar(value=c.get('comfy_temp_dir',''))
    result=tk.StringVar(value='未実行')
    ttk.Checkbutton(parent,text='ComfyUI側にも永続保存（SaveImage）',variable=output).pack(anchor='w')
    ttk.Checkbutton(parent,text='保存成功後にtemp画像を削除',variable=enabled).pack(anchor='w')
    ttk.Label(parent,text='ComfyUI/temp の絶対パス').pack(anchor='w',pady=(8,0))
    ttk.Entry(parent,textvariable=directory).pack(fill='x')
    def browse():
        value=filedialog.askdirectory(parent=parent)
        if value:directory.set(value)
    def detect():
        value=temp_cleanup.detect(root)
        if value:directory.set(value);result.set('標準フォルダを検出しました')
        else:result.set('一意に検出できません。手動で選択してください')
    ttk.Button(parent,text='参照',command=browse).pack(anchor='w')
    ttk.Button(parent,text='自動検出',command=detect).pack(anchor='w')
    def save():
        if busy() or active[0]:raise ValueError('生成または整理中は設定を変更できません')
        value=directory.get().strip()
        if enabled.get() and not output.get() and not temp_cleanup.valid_directory(value):
            raise ValueError('有効なtempフォルダを指定してください')
        p=root/'config.json';data=settings.read(p)
        data.update(save_comfy_output=output.get(),delete_comfy_temp=enabled.get(),comfy_temp_dir=value)
        engine.save_json(p,data);on_save(data)
        result.set('共通設定を保存しました')
        return settings.resolve(root)
    def save_ui():
        try:save()
        except (OSError,ValueError) as exc:messagebox.showerror('ComfyUI設定',str(exc),parent=parent)
    ttk.Button(parent,text='共通設定を保存',command=save_ui).pack(anchor='w',pady=8)
    active=[False];q=queue.Queue()
    def run(delete):
        try:c=save()
        except (OSError,ValueError) as exc:messagebox.showerror('temp整理',str(exc),parent=parent);return
        if delete and not messagebox.askyesno('temp整理','完成記録と保存画像のSHA256が一致するtemp画像のみ削除します。実行しますか？',parent=parent):return
        active[0]=True;result.set('確認中…')
        def work():
            try:q.put((True,temp_cleanup.historical(c,root,delete)))
            except Exception as exc:q.put((False,str(exc)))
        def poll():
            try:ok,data=q.get_nowait()
            except queue.Empty:parent.after(200,poll);return
            active[0]=False;result.set(str(data) if ok else 'エラー: '+data)
        threading.Thread(target=work,daemon=False).start();parent.after(200,poll)
    ttk.Button(parent,text='過去のtemp画像を確認（削除なし）',command=lambda:run(False)).pack(anchor='w',pady=4)
    ttk.Button(parent,text='転送確認済みtemp画像を整理',command=lambda:run(True)).pack(anchor='w',pady=4)
    ttk.Label(parent,textvariable=result,wraplength=750).pack(anchor='w',pady=8)
    ttk.Label(parent,text='生成記録がない画像、未完成画像、内容が異なる画像、outputは削除しません。',wraplength=750).pack(anchor='w')
    return active

def counter(parent,grid=False):
    counts={}
    text=tk.StringVar(value='temp削除: 未実行')
    line=ttk.Frame(parent)
    if grid:line.grid(row=10,column=0,columnspan=4,sticky='ew')
    else:line.pack(side='bottom',fill='x')
    label=ttk.Label(line,textvariable=text);label.pack(side='left')
    def details():
        win=tk.Toplevel(parent);win.title('temp削除詳細');win.geometry('800x450')
        body=tk.Text(win,wrap='word');body.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(win,command=body.yview);scroll.pack(side='right',fill='y');body.configure(yscrollcommand=scroll.set)
        body.insert('1.0','\n'.join(f'{k} = {v}' for k,v in counts.items()) or '未実行');body.configure(state='disabled')
    ttk.Button(line,text='削除詳細',command=details).pack(side='right')
    def update(meta):
        outcome=meta.get('temp_cleanup_result')
        if not outcome:return
        counts[outcome]=counts.get(outcome,0)+1
        errors=sum(v for k,v in counts.items() if k.startswith('error'))
        deleted=counts.get('deleted',0)
        other=sum(counts.values())-errors-deleted
        text.set(f'temp削除（起動後累計）: 成功 {deleted} / 失敗 {errors} / その他 {other}')
    return update
