"""Export an existing gallery image without modifying its original."""
import tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
import pixel_export

def open_dialog(parent,source,destination,kind='character'):
    win=tk.Toplevel(parent);win.title('ドット絵素材に変換');win.geometry('560x420');win.transient(parent)
    ttk.Label(win,text=Path(source).name).pack(anchor='w',padx=10,pady=6)
    frame=ttk.Frame(win,padding=10);frame.pack(fill='x')
    fields={}
    for row,(key,label,value) in enumerate([('width','横ドット数',64),('height','縦ドット数',96 if kind=='character' else 64),('colors','最大色数（透明色を除く）',32),('scale','プレビュー拡大倍率',4)]):
        ttk.Label(frame,text=label).grid(row=row,column=0,sticky='w',pady=5)
        v=tk.StringVar(value=str(value));fields[key]=v
        ttk.Entry(frame,textvariable=v,width=12).grid(row=row,column=1,sticky='w')
    dither=tk.StringVar(value='none')
    ttk.Label(frame,text='ディザリング').grid(row=4,column=0,sticky='w')
    ttk.Combobox(frame,textvariable=dither,values=('none','floyd'),state='readonly').grid(row=4,column=1,sticky='w')
    ttk.Label(win,text='縦横比を維持して縮小・減色します。透明余白を追加し、元の背景は除去しません。生成画像・評価は変更しません。',wraplength=520).pack(padx=10,pady=8)
    def save():
        try:
            folder,info=pixel_export.export(source,destination,**{k:int(v.get()) for k,v in fields.items()},dither=dither.get())
            messagebox.showinfo('変換完了',f"実際の色数: {info['actual_colors']}\n保存先: {folder}",parent=win)
        except Exception as e:messagebox.showerror('変換エラー',str(e),parent=win)
    ttk.Button(win,text='変換して別フォルダに保存',command=save).pack(pady=8)
