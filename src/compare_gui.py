"""Compare up to four manually pinned images, without changing their ratings."""
import tkinter as tk
from tkinter import ttk,messagebox
import json
import threading
import queue
import output_check

def compare(parent,items,thumb):
    win=tk.Toplevel(parent);win.title('画像比較');win.geometry('1100x720')
    refs=[]
    for i,(p,m) in enumerate(items):
        win.columnconfigure(i,weight=1)
        frame=ttk.Frame(win,padding=5);frame.grid(row=0,column=i,sticky='nsew')
        try:
            img=thumb(p.parent/m['image'],(250,340));refs.append(img);ttk.Label(frame,image=img).pack()
        except (OSError,ValueError,tk.TclError):ttk.Label(frame,text='読込不可').pack()
        ttk.Label(frame,text=f"{p.parent.name}/{m['image']} | ★{m.get('rating') or '-'}",wraplength=240).pack()
        text=tk.Text(frame,width=30,height=16,wrap='word')
        text.pack(fill='both',expand=True)
        text.insert('end',json.dumps(m.get('genes',{}),ensure_ascii=False,indent=2)+'\n\n'+m.get('positive_prompt',''))
        text.configure(state='disabled')
    win.refs=refs

def check(parent,items):
    win=tk.Toplevel(parent);win.title('画像出力検査（読み取り専用）');win.geometry('850x550')
    status=ttk.Label(win,text='検査中…');status.pack(anchor='w')
    text=tk.Text(win,wrap='word');text.pack(fill='both',expand=True)
    events=queue.Queue()
    def work():
        try:events.put(('done',output_check.scan(items)))
        except Exception as e:events.put(('error',str(e)))
    def poll():
        try:kind,data=events.get_nowait()
        except queue.Empty:win.after(100,poll);return
        if kind=='error':status.configure(text=data);return
        issues=[(p,q) for p,q in data if q['flags']]
        status.configure(text=f'検査 {len(data)}枚 / 要確認 {len(issues)}枚')
        text.insert('end','技術的な検査です。画風、人体、姿勢の良否は判定しません。\n\n')
        for p,q in issues:text.insert('end',str(p)+' | '+', '.join(q['flags'])+' '+q.get('error','')+'\n')
        text.configure(state='disabled')
    threading.Thread(target=work,daemon=True).start();win.after(100,poll)
