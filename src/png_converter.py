"""Password-gated, reversible conversion of local PNG files."""
import os
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from pathlib import Path
from paths import ROOT
import private_png,local_password

def candidates(root):
    for folder,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if d.lower() not in ('temp','.git','__pycache__','venv','.venv') and not (Path(folder)/d).is_symlink()]
        for name in files:
            p=Path(folder)/name
            if p.suffix.lower()=='.png' and not p.is_symlink():yield p

def main():
    win=tk.Tk();win.withdraw()
    if not local_password.authorize(win):win.destroy();return
    win.title('PNG形式変換');win.geometry('700x450');win.deiconify()
    folder=tk.StringVar(value=str(ROOT))
    bar=ttk.Frame(win);bar.pack(fill='x',padx=10,pady=10)
    ttk.Entry(bar,textvariable=folder).pack(side='left',fill='x',expand=True)
    def choose():
        p=filedialog.askdirectory(initialdir=folder.get(),parent=win)
        if p:folder.set(p)
    ttk.Button(bar,text='選択',command=choose).pack(side='right')
    ttk.Label(win,text='サブフォルダを含むPNGを変換（temp除外）。ファイル名・JSONは維持。').pack()
    ttk.Label(win,text='CharacterExplorer・関連生成ツールを終了してから実行してください。').pack()
    log=tk.Text(win,height=16);log.pack(fill='both',expand=True,padx=10,pady=8)
    def run(protect):
        root=Path(folder.get()).resolve()
        if not root.is_dir() or not root.is_relative_to(ROOT.resolve()):
            messagebox.showerror('対象エラー','local配下のフォルダを指定してください',parent=win);return
        if any(ROOT.rglob('.generation.lock')):
            messagebox.showerror('実行中','生成ロックが存在します。生成終了後に実行してください',parent=win);return
        files=list(candidates(root))
        if not messagebox.askyesno('確認',f'{len(files)}枚を対象に'+('独自形式へ変換' if protect else '標準PNGへ復元')+'します。元ファイルは置換されます。',parent=win):return
        done=skip=0;errors=[]
        for p in files:
            try:
                if private_png.convert(p,protect):done+=1
                else:skip+=1
            except (OSError,ValueError,SyntaxError,ImportError) as e:errors.append(f'{p}: {e}')
        log.delete('1.0','end');log.insert('end',f'変換 {done} / 変更不要 {skip} / 失敗 {len(errors)}\n'+'\n'.join(errors))
    row=ttk.Frame(win);row.pack(pady=8)
    ttk.Button(row,text='PNG → 独自形式',command=lambda:run(True)).pack(side='left',padx=5)
    ttk.Button(row,text='独自形式 → PNG',command=lambda:run(False)).pack(side='left',padx=5)
    win.mainloop()

if __name__=='__main__':main()
