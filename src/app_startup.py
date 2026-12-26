"""Shared authentication and opt-in local ComfyUI bootstrap."""
import json,os,subprocess,time,threading,queue
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from tkinter import filedialog,messagebox,ttk
import tkinter as tk
import local_password,engine
from paths import ROOT

def ready(server):
    try:
        with urlopen(server.rstrip('/')+'/system_stats',timeout=2) as response:
            data=json.load(response)
        return isinstance(data,dict) and 'system' in data and 'devices' in data
    except (OSError,ValueError,TypeError):return False

def local_server(server):
    try:
        u=urlsplit(server)
        return u.scheme in ('http','https') and u.hostname in ('127.0.0.1','localhost','::1') and not u.username
    except ValueError:return False

def launch_batch(path):
    path=Path(path).resolve()
    if os.name!='nt' or not path.is_file() or path.suffix.lower() not in ('.bat','.cmd'):
        raise ValueError('WindowsのComfyUI起動BAT/CMDを指定してください')
    # cmd receives a quoted path; reject expansion metacharacters in the path.
    if any(c in str(path) for c in '%!&|<>^"'):
        raise ValueError('起動ファイルのパスに使用できない文字があります')
    return subprocess.Popen(['cmd.exe','/d','/c','call',str(path)],cwd=str(path.parent),
                            creationflags=subprocess.CREATE_NEW_CONSOLE)

def authenticate(win):
    win.withdraw()
    if not local_password.authorize(win):
        win.destroy();return False
    return True

def prepare(win,server,root=ROOT):
    """Call after authentication, before constructing the main controls."""
    if ready(server):return check_temp(win,root)
    if not local_server(server):
        return messagebox.askyesno('ComfyUI未接続','外部サーバーには自動起動できません。オフラインで開きますか？',parent=win)
    config_path=Path(root)/'comfy_startup.json'
    try:cfg=engine.load_json(config_path)
    except (OSError,ValueError):cfg={}
    path=Path(cfg.get('launcher',''))
    if not path.is_file():
        selected=filedialog.askopenfilename(parent=win,title='ComfyUIの起動BATを選択（run_nvidia_gpu.bat等）',filetypes=[('Windows起動ファイル','*.bat *.cmd')])
        if not selected:return messagebox.askyesno('ComfyUI未接続','オフラインで開きますか？',parent=win)
        path=Path(selected)
        engine.save_json(config_path,{'launcher':str(path.resolve())})
    dialog=tk.Toplevel(win);dialog.title('ComfyUI起動');dialog.resizable(False,False)
    message=tk.StringVar(value='ComfyUIのAPI接続を確認しています…')
    ttk.Label(dialog,textvariable=message,padding=20).pack()
    cancelled=threading.Event();results=queue.Queue();out=[False]
    def work():
        try:
            if not ready(server):
                launch_batch(path)
                deadline=time.monotonic()+180
                while not cancelled.is_set() and time.monotonic()<deadline:
                    if ready(server):results.put((True,''));return
                    cancelled.wait(1)
                results.put((False,'起動確認がタイムアウトしました'))
            else:results.put((True,''))
        except Exception as exc:results.put((False,str(exc)))
    def cancel():
        cancelled.set();dialog.destroy()
    def poll():
        try:ok,msg=results.get_nowait()
        except queue.Empty:dialog.after(200,poll);return
        out[0]=ok;dialog.destroy()
        if not ok:messagebox.showwarning('ComfyUI起動',msg,parent=win)
    ttk.Button(dialog,text='待機を中止',command=cancel).pack(pady=8)
    dialog.protocol('WM_DELETE_WINDOW',cancel);dialog.grab_set()
    threading.Thread(target=work,daemon=True).start();dialog.after(200,poll);win.wait_window(dialog)
    if out[0]:return check_temp(win,root)
    return messagebox.askyesno('ComfyUI未接続','オフラインで開きますか？ 起動済みプロセスは停止しません。',parent=win)


def check_temp(win,root):
    import settings,temp_cleanup
    config=settings.resolve(root)
    if config.get('delete_comfy_temp') and not config.get('save_comfy_output') and local_server(config['server']) and not temp_cleanup.valid_directory(config.get('comfy_temp_dir','')):
        messagebox.showwarning('temp削除設定','tempフォルダが未設定または無効です。ComfyUI設定から指定してください。画像生成は可能ですが一時画像は残ります。',parent=win)
    return True
