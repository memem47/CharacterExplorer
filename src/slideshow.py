"""Full-screen review of a snapshot of the filtered gallery. No permanent deletion."""
import tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
import settings
import engine

def next_index(index,count,delta=1):
    return (index+delta)%count if count else 0

def mark(path,value):
    path=Path(path)
    meta=settings.read(path)
    if meta.get('status')!='completed' or not (path.parent/meta['image']).is_file():
        raise ValueError('完成画像のみ指定できます')
    meta['discard_candidate']=bool(value)
    engine.save_json(path,meta)
    return meta

def open_viewer(parent,items,start,rate,on_close):
    from PIL import Image,ImageTk
    if not items:return
    items=list(items)
    win=tk.Toplevel(parent);win.title('画像レビュー');win.attributes('-fullscreen',True);win.configure(bg='black')
    index=max(0,min(start,len(items)-1));playing=True;job=None;resize_job=None;photo=None;source=None;closed=False
    interval=tk.StringVar(value='3');status=tk.StringVar();play_label=tk.StringVar(value='一時停止')
    footer=ttk.Frame(win,padding=4);footer.pack(side='bottom',fill='x')
    cv=tk.Canvas(win,bg='black',highlightthickness=0);cv.pack(fill='both',expand=True)
    def cancel():
        nonlocal job
        if job is not None:win.after_cancel(job);job=None
    def schedule():
        nonlocal job
        cancel()
        if playing and not closed:job=win.after(int(interval.get())*1000,advance)
    def draw():
        nonlocal photo,resize_job
        if resize_job is not None:win.after_cancel(resize_job);resize_job=None
        cv.delete('all')
        if source is None:
            cv.create_text(cv.winfo_width()/2,cv.winfo_height()/2,text='画像読込不可',fill='white');return
        w,h=max(1,cv.winfo_width()),max(1,cv.winfo_height())
        scale=min(w/source.width,h/source.height)
        im=source.resize((max(1,round(source.width*scale)),max(1,round(source.height*scale))),Image.Resampling.LANCZOS)
        photo=ImageTk.PhotoImage(im,master=cv);cv.create_image(w/2,h/2,image=photo)
    def resize(event=None):
        nonlocal resize_job
        if resize_job is not None:win.after_cancel(resize_job)
        resize_job=win.after(60,draw)
    def show():
        nonlocal source
        p,m=items[index]
        try:
            m=settings.read(p);items[index]=(p,m)
            with Image.open(p.parent/m['image']) as im:source=im.convert('RGB')
        except (OSError,ValueError,KeyError):source=None
        status.set(f'{index+1}/{len(items)}  |  評価 {m.get("rating") or "-"}  |  '+('削除候補  |  ' if m.get('discard_candidate') else '')+m.get('image',''))
        draw();schedule()
    def step(delta=1):
        nonlocal index
        index=next_index(index,len(items),delta);show()
    def advance():
        nonlocal job
        job=None
        if playing:step()
    def toggle():
        nonlocal playing
        playing=not playing;play_label.set('一時停止' if playing else '再生');schedule()
    def score(n):
        cancel()
        p,m=items[index]
        try:rate(p,n);step()
        except Exception as exc:messagebox.showerror('評価エラー',str(exc),parent=win);schedule()
    def discard():
        cancel()
        p,m=items[index]
        try:
            current=settings.read(p);mark(p,not current.get('discard_candidate',False));show()
        except Exception as exc:messagebox.showerror('指定エラー',str(exc),parent=win);schedule()
    def close():
        nonlocal closed
        closed=True;cancel()
        if resize_job is not None:win.after_cancel(resize_job)
        win.destroy();on_close()
    ttk.Button(footer,text='前',command=lambda:step(-1)).pack(side='left')
    ttk.Button(footer,textvariable=play_label,command=toggle).pack(side='left')
    ttk.Button(footer,text='次',command=step).pack(side='left')
    box=ttk.Combobox(footer,textvariable=interval,values=('1','2','3','5','10','15'),state='readonly',width=3);box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda e:schedule())
    ttk.Label(footer,text='秒').pack(side='left')
    for n in range(1,6):ttk.Button(footer,text=str(n)+'★',width=3,command=lambda n=n:score(n)).pack(side='left')
    ttk.Button(footer,text='削除候補 D',command=discard).pack(side='left',padx=4)
    ttk.Button(footer,text='終了 Esc',command=close).pack(side='right')
    ttk.Label(footer,textvariable=status).pack(side='left',fill='x',expand=True)
    def key(event):
        k=event.keysym
        if k=='Escape':close()
        elif k=='space':toggle()
        elif k=='Left':step(-1)
        elif k=='Right':step()
        elif k in ('1','2','3','4','5'):score(int(k))
        elif k.lower()=='g':score(5)
        elif k.lower()=='d' or k=='Delete':discard()
        else:return
        return 'break'
    win.bind('<KeyPress>',key);cv.bind('<Configure>',resize)
    cv.bind('<Button-1>',lambda e:(cv.focus_set(),toggle()))
    win.protocol('WM_DELETE_WINDOW',close);win.grab_set();cv.focus_set();show()
    return win
