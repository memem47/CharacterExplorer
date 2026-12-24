"""Shared local password verifier; no plaintext password is stored."""
import hashlib
import hmac
import json
import os
import secrets
from paths import ROOT

def path(root=ROOT):return root/'access_password.json'

def derive(password,salt,rounds=600000):
    return hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),salt,rounds)

def create(password,root=ROOT):
    if len(password)<8:raise ValueError('8文字以上のパスワードを指定してください')
    salt=secrets.token_bytes(16)
    data=dict(salt=salt.hex(),rounds=600000,hash=derive(password,salt).hex())
    p=path(root);p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f)

def verify(password,root=ROOT):
    try:
        d=json.loads(path(root).read_text(encoding='utf-8'))
        return hmac.compare_digest(derive(password,bytes.fromhex(d['salt']),d['rounds']),bytes.fromhex(d['hash']))
    except (OSError,ValueError,KeyError,TypeError):return False

def authorize(parent,root=ROOT):
    from tkinter import simpledialog,messagebox
    if not path(root).exists():
        a=simpledialog.askstring('初回設定','共通パスワード（8文字以上）',show='*',parent=parent)
        if a is None:return False
        b=simpledialog.askstring('初回設定','確認のため再入力',show='*',parent=parent)
        if a!=b or len(a)<8:
            messagebox.showerror('設定失敗','8文字以上で一致させてください',parent=parent);return False
        try:create(a,root)
        except (OSError,ValueError) as e:
            messagebox.showerror('設定失敗',str(e),parent=parent);return False
        return True
    a=simpledialog.askstring('認証','共通パスワード',show='*',parent=parent)
    if a is None:return False
    if verify(a,root):return True
    messagebox.showerror('認証失敗','パスワードが違います',parent=parent);return False
