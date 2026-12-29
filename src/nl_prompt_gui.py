"""Local natural-language prompt panel; inference off the Tk thread."""
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox
import ollama_client as oc
import nl_prompt_converter as conv

def panel(parent,snapshot,apply,activate,busy=lambda:False):
    top=ttk.Frame(parent);top.pack(fill='x')
    url=tk.StringVar(value=oc.DEFAULT_URL);model=tk.StringVar(value='qwen3:4b')
    temperature=tk.StringVar(value='0.1');think=tk.BooleanVar(value=False)
    ttk.Label(top,text='Ollama').pack(side='left');ttk.Entry(top,textvariable=url,width=26).pack(side='left')
    models=ttk.Combobox(top,textvariable=model,width=22);models.pack(side='left')
    ttk.Checkbutton(top,text='Thinking',variable=think).pack(side='left')
    ttk.Label(top,text='温度').pack(side='left');ttk.Entry(top,textvariable=temperature,width=5).pack(side='left')
    status=tk.StringVar(value='Ollamaを起動して接続確認してください')
    mode=tk.StringVar(value='新規作成')
    row=ttk.Frame(parent);row.pack(fill='x',pady=4)
    for name in ('新規作成','現在の設定を修正'):
        ttk.Radiobutton(row,text=name,variable=mode,value=name).pack(side='left')
    axes={}
    for key,label in zip(conv.AXES,('顔立ち','表情','衣装・装備','視点・構図','姿勢','画風')):
        axes[key]=tk.BooleanVar(value=True);ttk.Checkbutton(row,text=label,variable=axes[key]).pack(side='left')
    ttk.Label(parent,text='日本語・英語の指示（チェックした項目だけを変更）').pack(anchor='w')
    source=tk.Text(parent,height=5,wrap='word');source.pack(fill='x')
    ttk.Label(parent,text='変換結果（JSONを確認・編集してから反映）').pack(anchor='w')
    output=tk.Text(parent,height=12,wrap='word');output.pack(fill='both',expand=True)
    ttk.Label(parent,textvariable=status,wraplength=850).pack(anchor='w')
    running=[False];last=[None];buttons=[]
    def start(work,done):
        if running[0]:return
        running[0]=True
        for b in buttons:b.configure(state='disabled')
        q=queue.Queue()
        def run():
            try:q.put((True,work()))
            except Exception as exc:q.put((False,str(exc)))
        def poll():
            try:ok,value=q.get_nowait()
            except queue.Empty:parent.after(150,poll);return
            running[0]=False
            for b in buttons:b.configure(state='normal')
            if ok:
                try:done(value)
                except Exception as exc:status.set('失敗');messagebox.showerror('自然言語AI',str(exc),parent=parent)
            else:status.set('失敗');messagebox.showerror('Ollama',value,parent=parent)
        threading.Thread(target=run,daemon=True).start();parent.after(150,poll)
    def connect():
        endpoint=url.get().strip()
        def done(names):
            names=[n for n in names if not n.endswith('-cloud') and ':cloud' not in n]
            models.configure(values=names)
            if names and model.get() not in names:model.set(names[0])
            status.set('接続成功 / モデル '+str(len(names))+'件')
        start(lambda:oc.models(endpoint),done)
    def convert():
        if busy():messagebox.showinfo('自然言語AI','画像生成が終わってから実行してください',parent=parent);return
        last[0]=None;output.delete('1.0','end')
        selected=tuple(k for k,v in axes.items() if v.get())
        try:
            current=snapshot();temp=float(temperature.get())
            text=source.get('1.0','end-1c');endpoint=url.get().strip();name=model.get().strip();thinking=think.get()
            revision=mode.get()=='現在の設定を修正'
        except Exception as exc:messagebox.showerror('設定',str(exc),parent=parent);return
        status.set('推論中（終了時にLLM解放を要求）')
        def done(value):
            result,seconds=value;last[0]=(selected,current)
            output.insert('1.0',json.dumps(result,ensure_ascii=False,indent=2))
            status.set(f'変換完了 {seconds:.2f}秒 / 未反映')
        start(lambda:conv.convert(text,selected,name,current=current if revision else None,base_url=endpoint,temperature=temp,think=thinking),done)
    def reflect():
        if last[0] is None:return
        try:
            selected,original=last[0];current=snapshot()
            if any(current[k]!=original[k] for k in selected):
                raise ValueError('変換後に対象設定が変更されています。再変換してください')
            data=conv.merge(current,json.loads(output.get('1.0','end-1c')),selected)
            if not messagebox.askyesno('反映','選択した要素の編集欄を置き換えます。保存済みプリセットは変更しません。続けますか？',parent=parent):return
            apply(data,selected);last[0]=None;status.set('反映済み');activate()
        except Exception as exc:messagebox.showerror('反映',str(exc),parent=parent)
    button=ttk.Button(top,text='接続確認・モデル取得',command=connect);button.pack(side='left');buttons.append(button)
    bottom=ttk.Frame(parent);bottom.pack(fill='x')
    for label,fn in [('AIプロンプト変換',convert),('プロンプト合成へ反映',reflect)]:
        b=ttk.Button(bottom,text=label,command=fn);b.pack(side='left');buttons.append(b)
    return lambda:running[0]
