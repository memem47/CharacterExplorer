"""Shared local character library editor."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
import character_library as lib

def panel(parent,root,on_change=lambda:None):
    body=ttk.Panedwindow(parent,orient='horizontal');body.pack(fill='both',expand=True)
    left=ttk.Frame(body,padding=5);right=ttk.Frame(body,padding=5)
    body.add(left,weight=1);body.add(right,weight=3)
    ttk.Label(left,text='登録キャラクター').pack(anchor='w')
    listing=tk.Listbox(left,exportselection=False,width=28);listing.pack(fill='both',expand=True)
    name=tk.StringVar();status=tk.StringVar()
    ttk.Label(right,text='キャラクター名').pack(anchor='w')
    ttk.Entry(right,textvariable=name).pack(fill='x')
    def text_field(label,height=7):
        ttk.Label(right,text=label).pack(anchor='w',pady=(8,0))
        frame=ttk.Frame(right);frame.pack(fill='both',expand=True)
        t=tk.Text(frame,height=height,wrap='word');t.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(frame,command=t.yview);sb.pack(side='right',fill='y');t.configure(yscrollcommand=sb.set)
        return t
    full=text_field('全身用プロンプト')
    portrait=text_field('顔アップ用プロンプト（空欄なら全身用を使用）')
    neg=text_field('共通Negative',3)
    portrait_neg=text_field('顔アップ追加Negative',3)
    current=[None]
    def values():return (name.get().strip(),full.get('1.0','end-1c').strip(),portrait.get('1.0','end-1c').strip(),neg.get('1.0','end-1c').strip(),portrait_neg.get('1.0','end-1c').strip())
    def dirty():
        d=current[0] or {}
        return values()!=(d.get('name',''),d.get('prompt',''),d.get('portrait_prompt',''),d.get('negative',''),d.get('portrait_negative',''))
    def allow():return not dirty() or messagebox.askyesno('未保存の編集','編集内容を破棄しますか？',parent=parent)
    def show(data=None):
        current[0]=data
        d=data or {};name.set(d.get('name',''))
        for t,k in ((full,'prompt'),(portrait,'portrait_prompt'),(neg,'negative'),(portrait_neg,'portrait_negative')):
            t.delete('1.0','end');t.insert('1.0',d.get(k,''))
    def refresh(selected=None):
        listing.delete(0,'end')
        for i,n in enumerate(lib.listing(root)):
            listing.insert('end',n)
            if n==selected:listing.selection_set(i);listing.see(i)
    def error(exc):messagebox.showerror('キャラクター管理',str(exc),parent=parent)
    def choose(event=None):
        sel=listing.curselection()
        if not sel:return
        n=listing.get(sel[0])
        if current[0] and n==current[0]['name']:return
        if not allow():refresh((current[0] or {}).get('name'));return
        try:show(lib.load(n,root))
        except Exception as exc:error(exc)
    listing.bind('<<ListboxSelect>>',choose)
    def new():
        if allow():show();refresh()
    def reload():
        if not allow():return
        try:
            n=(current[0] or {}).get('name')
            show(lib.load(n,root) if n in lib.listing(root) else None);refresh((current[0] or {}).get('name'))
        except Exception as exc:error(exc)
    def save(duplicate=False):
        try:
            n,p,q,v,z=values();old=(current[0] or {}).get('name')
            if duplicate:
                if not old:raise ValueError('複製元を選択してください')
                n=simpledialog.askstring('複製','新しいキャラクター名',initialvalue=n+' copy',parent=parent)
                if n is None:return
                n=n.strip()
            elif old and n!=old and not messagebox.askyesno('名前変更',f'{old} → {n} に変更しますか？',parent=parent):return
            lib.edit_record(old,n,p,q,root,duplicate=duplicate,expected=current[0],negative=v,portrait_negative=z)
            show(lib.load(n,root));refresh(n);on_change();status.set('保存しました: '+n)
        except Exception as exc:error(exc)
    def delete():
        d=current[0]
        if not d:return
        if not messagebox.askyesno('削除確認',d['name']+' の登録設定を削除しますか？生成済み画像・評価は残ります。',parent=parent):return
        try:lib.delete_record(d['name'],root,expected=d);show();refresh();on_change();status.set('登録を削除しました')
        except Exception as exc:error(exc)
    def import_file():
        if not allow():return
        path=filedialog.askopenfilename(parent=parent,filetypes=[('JSON','*.json')])
        if not path:return
        overwrite=messagebox.askyesnocancel('JSON取込','同名キャラを更新しますか？ はい＝更新、いいえ＝既存保持',parent=parent)
        if overwrite is None:return
        try:
            added,skipped=lib.import_presets(path,root,overwrite=overwrite)
            n=added[0] if added else (current[0] or {}).get('name')
            show(lib.load(n,root) if n else None);refresh(n);on_change()
            status.set(f'登録・更新 {len(added)}件 / 保持 {len(skipped)}件')
        except Exception as exc:error(exc)
    def export(all_names=False):
        names=lib.listing(root) if all_names else [(current[0] or {}).get('name')]
        if not all(names):return
        path=filedialog.asksaveasfilename(parent=parent,defaultextension='.json',filetypes=[('JSON','*.json')])
        if not path:return
        try:lib.export_presets(path,names,root);status.set('保存済み設定をJSON出力しました')
        except Exception as exc:error(exc)
    actions=ttk.Frame(right);actions.pack(fill='x',pady=6)
    for label,fn in [('新規',new),('保存・名前変更',save),('複製',lambda:save(True)),('削除',delete),('再読込',reload)]:
        ttk.Button(actions,text=label,command=fn).pack(side='left',padx=2)
    row=ttk.Frame(right);row.pack(fill='x')
    for label,fn in [('JSON取込',import_file),('選択キャラ出力',export),('全キャラ出力',lambda:export(True))]:
        ttk.Button(row,text=label,command=fn).pack(side='left',padx=2)
    ttk.Label(right,textvariable=status).pack(anchor='w')
    refresh()
    return reload
