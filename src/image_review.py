"""Standalone recursive image review. No generation or ComfyUI connection."""
import private_png
import review_picker
import os
import random
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk,ImageOps
import settings,engine,gallery_model,gallery_search
from paths import REPO,ROOT

EXTENSIONS={'.png','.jpg','.jpeg','.webp','.bmp','.gif','.tif','.tiff'}

def scan(root):
    root=Path(root).resolve()
    images=[]
    for folder,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if d not in ('.git','__pycache__','.venv','venv','node_modules') and not (Path(folder)/d).is_symlink()]
        for name in files:
            p=Path(folder)/name
            if p.suffix.lower() in EXTENSIONS and not p.is_symlink():
                try:images.append((p.stat().st_mtime_ns,p))
                except OSError:pass
    images.sort(key=lambda x:(-x[0],str(x[1]).casefold()))
    return [p for _,p in images]

def shuffled_order(images,first=None,avoid_first=None,rng=None):
    """Shuffle without replacement; optionally retain current image or avoid boundary repeat."""
    result=list(images)
    (rng or random).shuffle(result)
    if first in result:
        result.remove(first);result.insert(0,first)
    elif len(result)>1 and result[0]==avoid_first:
        result[0],result[1]=result[1],result[0]
    return result

def metadata(image):
    p=Path(image).with_suffix('.json')
    try:
        m=settings.read(p)
        if isinstance(m,dict) and m.get('image')==Path(image).name:
            return p,m
    except (OSError,ValueError,TypeError):pass
    return None,{'image':Path(image).name}

def fit_size(size,viewport,actual=False):
    w,h=size;vw,vh=viewport
    factor=1 if actual else min(vw/w,vh/h)
    return max(1,round(w*factor)),max(1,round(h*factor))

def update_review(image,changes,root=REPO):
    image=Path(image).resolve();image.relative_to(Path(root).resolve())
    import record_lock
    with record_lock.hold(image.parent):
        p,m=metadata(image)
        if p is None or m.get('status')!='completed' or not image.is_file():
            raise ValueError('完成済みの生成記録がありません')
        if set(changes)-{'rating','discard_candidate'}:raise ValueError('不正な評価項目')
        if 'rating' in changes and changes['rating'] not in (None,1,2,3,4,5):raise ValueError('評価は1〜5')
        m.update(changes);engine.save_json(p,m)
        return m


def open_review(parent=None,initial=None,provider=None,on_close=None,on_change=None,on_delete=None):
    win=tk.Tk() if parent is None else tk.Toplevel(parent)
    if parent is None:
        import app_startup
        if not app_startup.authenticate(win):return None
    win.title('CharacterExplorer Image Review v1.4');win.attributes('-fullscreen',True)
    win.minsize(800,500)
    check_path=ROOT/'image_review_checks.json'
    try:
        checks=settings.read(check_path)
        if not isinstance(checks,dict):raise ValueError('チェック記録が不正')
    except FileNotFoundError:checks={}
    except (OSError,ValueError) as exc:
        messagebox.showerror('チェック記録',str(exc),parent=win);win.destroy();return
    images=[];visible=[];index=0;playing=True;job=None;resize_job=None;source=None;photo=None;closed=False
    shuffle=tk.BooleanVar(value=False)
    actual=tk.BooleanVar(value=False);interval=tk.StringVar(value='3');only=tk.StringVar(value='全画像')
    status=tk.StringVar();play_label=tk.StringVar(value='一時停止');checked=tk.BooleanVar()
    bar=ttk.Frame(win,padding=5);bar.pack(side='bottom',fill='x')
    search_panel=ttk.Frame(win);search_panel.pack(side='top',fill='x')
    search=gallery_search.Search(search_panel,ROOT,lambda:filter_images(current()))
    split=ttk.Panedwindow(win,orient='horizontal');split.pack(fill='both',expand=True)
    left=ttk.Frame(split);right=ttk.Frame(split,width=360);split.add(left,weight=4);split.add(right,weight=1)
    cv=tk.Canvas(left,bg='black',highlightthickness=0);cv.pack(fill='both',expand=True)
    path_label=ttk.Label(right,wraplength=340,justify='left');path_label.pack(fill='x',padx=5,pady=5)
    info=tk.Text(right,width=39,wrap='word',state='disabled',padx=6,pady=4)
    sb=ttk.Scrollbar(right,command=info.yview);sb.pack(side='right',fill='y');info.pack(side='left',fill='both',expand=True);info.configure(yscrollcommand=sb.set)
    info.tag_configure('heading',font=('TkDefaultFont',10,'bold'),spacing1=5,spacing3=2)
    def key_for(p):return p.relative_to(REPO).as_posix()
    def current():return visible[index] if visible else None
    def cancel():
        nonlocal job
        if job is not None:win.after_cancel(job);job=None
    def schedule():
        nonlocal job
        cancel()
        if playing and visible and not closed:job=win.after(int(interval.get())*1000,advance)
    def draw():
        nonlocal photo,resize_job
        resize_job=None;cv.delete('all')
        if source is None:
            cv.create_text(max(1,cv.winfo_width())/2,max(1,cv.winfo_height())/2,text='画像なし / 読込不可',fill='white');return
        vw,vh=max(1,cv.winfo_width()),max(1,cv.winfo_height())
        size=fit_size(source.size,(vw,vh),actual.get())
        im=source if size==source.size else source.resize(size,Image.Resampling.LANCZOS)
        photo=ImageTk.PhotoImage(im,master=cv)
        w,h=size;cw,ch=max(vw,w),max(vh,h)
        cv.configure(scrollregion=(0,0,cw,ch));cv.create_image(cw/2,ch/2,image=photo)
        cv.xview_moveto(max(0,(cw-vw)/2)/cw);cv.yview_moveto(max(0,(ch-vh)/2)/ch)
    def resize(event=None):
        nonlocal resize_job
        if resize_job is not None:win.after_cancel(resize_job)
        resize_job=win.after(70,draw)
    def show(reload_image=True):
        nonlocal source
        p=current()
        m={}
        if p is not None:
            mp,m=metadata(p)
            if reload_image:
                source=None
                try:
                    with private_png.open_image(p) as im:source=ImageOps.exif_transpose(im).convert('RGB')
                except (OSError,ValueError,Image.DecompressionBombError):pass
            checked.set(bool(checks.get(key_for(p))))
            path_label.configure(text=key_for(p))
            display=gallery_model.info_lines(mp or p,m)
            if mp is None:display.append('生成設定JSONなし')
            if source is not None:display.append(f'元画像: {source.width} × {source.height}')
            display.append('チェック済み' if checked.get() else '未チェック')
            status.set(f'{index+1}/{len(visible)} | 全{len(images)}枚 | '+('チェック済み' if checked.get() else '未チェック'))
        else:
            source=None;checked.set(False);path_label.configure(text='該当画像なし');display=[];status.set('0/0')
        info.configure(state='normal');info.delete('1.0','end')
        for line in display:info.insert('end',line+'\n','heading' if line.startswith('――') else ())
        info.configure(state='disabled');info.yview_moveto(0)
        if reload_image or p is None:draw()
        schedule()
    def filter_images(keep=None):
        nonlocal visible,index
        old=index
        visible=[p for p in images if only.get()=='全画像' or bool(checks.get(key_for(p)))==(only.get()=='チェック済み')]
        records=[(p,metadata(p)[1]) for p in visible]
        visible=[p for p,m in records if gallery_model.matches(p,m,search.query.get(),**search.options())]
        if shuffle.get():
            visible=shuffled_order(visible,first=keep);index=0
        else:index=visible.index(keep) if keep in visible else min(old,max(0,len(visible)-1))
        show()
    def refresh():
        nonlocal images
        keep=current() or initial
        images=scan(REPO) if provider is None else list(dict.fromkeys(Path(p).resolve() for p in provider()))
        search.update_models([(p,metadata(p)[1]) for p in images])
        filter_images(keep)
    def step(delta=1):
        nonlocal index,visible
        if visible:
            if shuffle.get() and delta>0 and index==len(visible)-1:
                visible=shuffled_order(visible,avoid_first=current());index=0
            else:index=(index+delta)%len(visible)
        show()
    def toggle_shuffle():
        filter_images(current())
    def advance():
        nonlocal job
        job=None
        if playing:step()
    def toggle():
        nonlocal playing
        playing=not playing;play_label.set('一時停止' if playing else '再生');schedule()
    def check():
        p=current()
        if p is None:return
        try:
            updated=dict(checks);k=key_for(p)
            if updated.get(k):updated.pop(k,None)
            else:updated[k]=True
            engine.save_json(check_path,updated);checks.clear();checks.update(updated)
            if only.get()!='全画像':filter_images(p)
            else:show(False)
        except Exception as exc:messagebox.showerror('チェック保存',str(exc),parent=win);schedule()
    def select_images():
        nonlocal playing
        playing=False;play_label.set('再生');cancel()
        def save_selection(selected):
            updated=dict(checks)
            for p in images:
                k=key_for(p)
                if p in selected:updated[k]=True
                else:updated.pop(k,None)
            engine.save_json(check_path,updated)
            checks.clear();checks.update(updated)
            only.set('チェック済み');filter_images(current())
        review_picker.open_picker(win,images,{p for p in images if checks.get(key_for(p))},save_selection,key_for)
    def rate(n):
        p=current()
        if p is None:return
        try:
            m=update_review(p,{'rating':n})
            if on_change is not None:on_change(p.with_suffix('.json'),m)
            show(False)
        except Exception as exc:messagebox.showerror('評価',str(exc),parent=win);schedule()
    def discard():
        p=current()
        if p is None:return
        try:
            _,m=metadata(p);m=update_review(p,{'discard_candidate':not m.get('discard_candidate',False)})
            if on_change is not None:on_change(p.with_suffix('.json'),m)
            show(False)
        except Exception as exc:messagebox.showerror('削除候補',str(exc),parent=win);schedule()
    delete_held=False
    def release_delete(event=None):
        nonlocal delete_held
        delete_held=False
    def delete_current():
        nonlocal index,playing,delete_held
        if delete_held:return
        delete_held=True
        p=current()
        if p is None:return
        playing=False;play_label.set('再生');cancel()
        try:
            mp,_=metadata(p)
            if mp is None:raise ValueError('対応する生成記録がありません')
            on_delete(mp)
            images.remove(p);visible.remove(p)
            index=min(index,max(0,len(visible)-1))
            show()
        except Exception as exc:messagebox.showerror('削除エラー',str(exc),parent=win)
    def close():
        nonlocal closed
        closed=True;cancel()
        if resize_job is not None:win.after_cancel(resize_job)
        win.destroy()
        if on_close is not None:on_close()
    for label,fn in [('前 ←',lambda:step(-1)),('次 →',step),('再読込 R',refresh)]:
        ttk.Button(bar,text=label,command=fn).pack(side='left')
    ttk.Button(bar,text='画像選択 T',command=select_images).pack(side='left')
    ttk.Button(bar,textvariable=play_label,command=toggle).pack(side='left')
    cb=ttk.Combobox(bar,textvariable=interval,values=('1','2','3','5','10','15','30'),width=3,state='readonly');cb.pack(side='left');cb.bind('<<ComboboxSelected>>',lambda e:schedule())
    ttk.Label(bar,text='秒').pack(side='left')
    ttk.Checkbutton(bar,text='ランダム S',variable=shuffle,command=toggle_shuffle).pack(side='left')
    ttk.Checkbutton(bar,text='原寸100%',variable=actual,command=draw).pack(side='left')
    ttk.Checkbutton(bar,text='チェック C',variable=checked,command=check).pack(side='left')
    cb=ttk.Combobox(bar,textvariable=only,values=('全画像','チェック済み','未チェック'),state='readonly',width=12);cb.pack(side='left');cb.bind('<<ComboboxSelected>>',lambda e:filter_images(current()))
    for n in range(1,6):ttk.Button(bar,text=f'{n}★',width=3,command=lambda n=n:rate(n)).pack(side='left')
    ttk.Button(bar,text='削除候補 D',command=discard).pack(side='left')
    if on_delete is not None:ttk.Label(bar,text='Delete: PNG/JSON完全削除').pack(side='left')
    ttk.Button(bar,text='終了 Esc',command=close).pack(side='right')
    ttk.Label(bar,textvariable=status).pack(side='left',fill='x',expand=True)
    def key(event):
        if isinstance(event.widget,(ttk.Combobox,ttk.Entry,tk.Entry,tk.Text)):return
        k=event.keysym.lower()
        if k=='escape':close()
        elif k=='space':toggle()
        elif k in ('left','up'):step(-1)
        elif k in ('right','down'):step()
        elif k=='t':select_images()
        elif k=='c':check()
        elif k=='r':refresh()
        elif k=='s':shuffle.set(not shuffle.get());toggle_shuffle()
        elif k in ('1','2','3','4','5'):rate(int(k))
        elif k=='g':rate(5)
        elif k=='delete' and on_delete is not None:delete_current()
        elif k in ('d','delete'):discard()
        elif k=='f11':win.attributes('-fullscreen',not bool(win.attributes('-fullscreen')))
        else:return
        return 'break'
    cv.bind('<Configure>',resize)
    cv.bind('<ButtonPress-1>',lambda e:cv.scan_mark(e.x,e.y))
    cv.bind('<B1-Motion>',lambda e:cv.scan_dragto(e.x,e.y,gain=1))
    win.bind('<KeyRelease-Delete>',release_delete);win.bind('<FocusOut>',release_delete)
    win.bind('<KeyPress>',key);win.protocol('WM_DELETE_WINDOW',close)
    if parent is None:win.deiconify()
    win.after_idle(refresh)
    if parent is not None:win.grab_set()
    cv.focus_set()
    return win

def main():
    win=open_review()
    if win is not None:win.mainloop()

if __name__=='__main__':main()
