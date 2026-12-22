"""Display repository roadmap without inventing a completion percentage."""
import tkinter as tk
from tkinter import ttk
from paths import REPO

def rows(path):
    result=[]
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('| v'):
            parts=[x.strip() for x in line.strip('|').split('|')]
            if len(parts)==3:result.append(parts)
    return result

def build(parent):
    data=rows(REPO/'ROADMAP.md')
    planned=sum(s=='計画' for _,_,s in data)
    retired=sum('撤回' in s or '廃止' in s or '移植済み' in s for _,_,s in data)
    registered=len(data)-planned-retired
    ttk.Label(parent,text=f'現在 v0.7.9.1 ｜ 登録済み段階 {registered} ｜ 計画 {planned} ｜ 旧・撤回 {retired}',wraplength=950).pack(anchor='w',pady=6)
    ttk.Label(parent,text='段階数は機能完成率ではありません。コード登録とWindows/GPU受入検証を区別しています。',wraplength=950).pack(anchor='w')
    box=ttk.Frame(parent);box.pack(fill='both',expand=True)
    tree=ttk.Treeview(box,columns=('version','task','status'),show='headings')
    for key,label,width in [('version','版',90),('task','開発内容',470),('status','状態',320)]:
        tree.heading(key,text=label);tree.column(key,width=width,stretch=key!='version')
    tree.pack(side='left',fill='both',expand=True)
    scroll=ttk.Scrollbar(box,command=tree.yview);scroll.pack(side='right',fill='y');tree.configure(yscrollcommand=scroll.set)
    for v,task,status in data:tree.insert('', 'end',values=(v,task,status))
