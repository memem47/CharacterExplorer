"""Explicit review of reusable appearance before saving; never infer image identity."""
import tkinter as tk
from tkinter import ttk,messagebox
import character_library as library

def save_image(parent,meta,root):
    roles=library.roles(meta)
    if not roles:
        messagebox.showinfo('キャラクター登録','人物画像を選択してください',parent=parent);return
    win=tk.Toplevel(parent);win.title('キャラクター名を付けて保存');win.geometry('740x560')
    name=tk.StringVar();role=tk.StringVar(value=roles[0]);note=tk.StringVar()
    ttk.Label(win,text='キャラクター名').pack(anchor='w',padx=8)
    ttk.Entry(win,textvariable=name).pack(fill='x',padx=8)
    ttk.Label(win,text='登録する人物（A/Bは元の生成指定であり、画像内の実際の人物との一致は要確認）',wraplength=690).pack(anchor='w',padx=8,pady=4)
    selector=ttk.Combobox(win,textvariable=role,values=roles,state='readonly');selector.pack(anchor='w',padx=8)
    ttk.Label(win,textvariable=note,wraplength=690).pack(anchor='w',padx=8,pady=4)
    ttk.Label(win,text='再利用する外見プロンプト（編集可）').pack(anchor='w',padx=8)
    entry=tk.Text(win,height=8,wrap='word');entry.pack(fill='both',expand=True,padx=8)
    ttk.Label(win,text='元のPositiveプロンプト（参照用）').pack(anchor='w',padx=8)
    original=tk.Text(win,height=6,wrap='word');original.pack(fill='both',expand=True,padx=8)
    original.insert('1.0',meta.get('positive_prompt',''));original.configure(state='disabled')
    def refresh(event=None):
        prompt,msg=library.extract(meta,role.get());note.set(msg)
        entry.delete('1.0','end');entry.insert('1.0',prompt)
    selector.bind('<<ComboboxSelected>>',refresh);refresh()
    def save():
        try:
            n=name.get().strip();p=library.path_for(n,root)
            overwrite=p.exists()
            if overwrite and not messagebox.askyesno('上書き確認','同名キャラクターを上書きしますか？',parent=win):return
            library.save(n,entry.get('1.0','end-1c'),meta,role.get(),root,overwrite=overwrite)
        except (OSError,ValueError) as exc:messagebox.showerror('登録エラー',str(exc),parent=win);return
        win.destroy()
    ttk.Button(win,text='保存',command=save).pack(pady=8)
    win.transient(parent);win.grab_set()
