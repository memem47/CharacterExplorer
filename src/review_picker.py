"""Paged thumbnail picker; no image or rating writes."""
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk,ImageOps
import private_png

def range_indices(a,b):
    return range(min(a,b),max(a,b)+1)

def apply_indices(selected,paths,indices,checked):
    result=set(selected)
    for i in indices:
        if 0<=i<len(paths):
            if checked:result.add(paths[i])
            else:result.discard(paths[i])
    return result

def rectangle_indices(start,end,cols,count):
    a,b=sorted((start[0],end[0]));c,d=sorted((start[1],end[1]))
    return [r*cols+k for r in range(c,d+1) for k in range(a,b+1) if 0<=k<cols and 0<=r*cols+k<count]

def open_picker(parent,images,initial,on_apply,label_for):
    paths=list(images);selected=set(initial);anchor=None;page=0
    win=tk.Toplevel(parent);win.title('サムネイル・画像選択');win.geometry('1200x850');win.minsize(650,450)
    win.transient(parent)
    previous_grab=parent.grab_current()
    win.grab_set()
    cols=6;rows=4;cw=180;ch=178;per=cols*rows
    photos=[];marks={};drag=None;rect=None;render_job=None
    summary=tk.StringVar()
    top=ttk.Frame(win,padding=6);top.pack(fill='x')
    ttk.Label(top,text='クリック: 切替 / Ctrl+クリック: 追加・解除 / Shift+クリック: 範囲 / ドラッグ: 矩形範囲').pack(side='top',anchor='w')
    ttk.Label(top,text='選択は全ページで保持。「選択画像を表示」でチェックを保存。').pack(side='top',anchor='w')
    controls=ttk.Frame(win,padding=6);controls.pack(fill='x',side='bottom')
    body=ttk.Frame(win);body.pack(fill='both',expand=True)
    cv=tk.Canvas(body,bg='#eeeeee',highlightthickness=0)
    sy=ttk.Scrollbar(body,orient='vertical',command=cv.yview);sx=ttk.Scrollbar(body,orient='horizontal',command=cv.xview)
    sy.pack(side='right',fill='y');sx.pack(side='bottom',fill='x');cv.pack(fill='both',expand=True)
    cv.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
    def update():
        summary.set(f'選択 {len(selected)} / {len(paths)} 枚 | {page+1}/{max(1,(len(paths)+per-1)//per)} ページ')
        for i,(border,mark) in marks.items():
            yes=paths[i] in selected
            cv.itemconfigure(border,outline='#2674d9' if yes else '#aaaaaa',width=3 if yes else 1)
            cv.itemconfigure(mark,text='☑' if yes else '☐',fill='#1457aa' if yes else '#444444')
    def render():
        nonlocal render_job,rect
        render_job=None;rect=None;cv.delete('all');photos.clear();marks.clear()
        cv.configure(scrollregion=(0,0,cols*cw,rows*ch))
        for j,p in enumerate(paths[page*per:(page+1)*per]):
            i=page*per+j;x=j%cols*cw;y=j//cols*ch
            border=cv.create_rectangle(x+3,y+3,x+cw-3,y+ch-3,fill='white')
            try:
                with private_png.open_image(p) as im:
                    im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((cw-16,ch-35),Image.Resampling.LANCZOS)
                    photo=ImageTk.PhotoImage(im,master=cv)
                photos.append(photo);cv.create_image(x+cw/2,y+(ch-28)/2,image=photo)
            except (OSError,ValueError,Image.DecompressionBombError):
                cv.create_text(x+cw/2,y+ch/2,text='読込不可')
            mark=cv.create_text(x+15,y+ch-17,text='☐',font=('TkDefaultFont',14))
            cv.create_text(x+30,y+ch-17,text=p.name[:19],anchor='w',font=('TkDefaultFont',9))
            marks[i]=(border,mark)
        update()
    def change_page(delta):
        nonlocal page,drag
        page=max(0,min(max(0,(len(paths)-1)//per),page+delta));drag=None
        cv.yview_moveto(0);cv.xview_moveto(0);render()
    def bulk(value,all_pages=True):
        nonlocal selected
        indices=range(len(paths)) if all_pages else range(page*per,min(len(paths),(page+1)*per))
        selected=apply_indices(selected,paths,indices,value);update()
    def cell(e):
        x,y=cv.canvasx(e.x),cv.canvasy(e.y)
        return int(x//cw),int(y//ch)
    def press(e):
        nonlocal drag
        cv.focus_set()
        drag=(cell(e),cv.canvasx(e.x),cv.canvasy(e.y),e.state)
    def motion(e):
        nonlocal rect
        if drag is None:return
        _,x,y,_=drag
        if rect is not None:cv.delete(rect)
        rect=cv.create_rectangle(x,y,cv.canvasx(e.x),cv.canvasy(e.y),outline='#2674d9',width=2,dash=(4,2))
    def release(e):
        nonlocal drag,rect,selected,anchor
        if drag is None:return
        start,x,y,state=drag;drag=None
        if rect is not None:cv.delete(rect);rect=None
        end=cell(e);i=page*per+start[1]*cols+start[0]
        moved=abs(cv.canvasx(e.x)-x)>6 or abs(cv.canvasy(e.y)-y)>6
        if moved:
            start=tuple(max(0,min(limit-1,v)) for v,limit in zip(start,(cols,rows)))
            end=tuple(max(0,min(limit-1,v)) for v,limit in zip(end,(cols,rows)))
            ids=[page*per+j for j in rectangle_indices(start,end,cols,per)]
            selected=apply_indices(selected,paths,ids,not bool(state&4))
        elif 0<=start[0]<cols and 0<=start[1]<rows and i<len(paths):
            if state&1 and anchor is not None:
                selected=apply_indices(selected,paths,range_indices(anchor,i),not bool(state&4))
            else:
                selected=apply_indices(selected,paths,[i],paths[i] not in selected);anchor=i
        update()
    def close():
        win.destroy()
        if previous_grab is not None and previous_grab.winfo_exists():previous_grab.grab_set()
    def apply():
        try:on_apply(selected)
        except Exception as exc:messagebox.showerror('チェック保存',str(exc),parent=win);return
        close()
    for text,fn in [('前ページ',lambda:change_page(-1)),('次ページ',lambda:change_page(1)),('全選択',lambda:bulk(True)),('全解除',lambda:bulk(False)),('ページ選択',lambda:bulk(True,False)),('ページ解除',lambda:bulk(False,False))]:
        ttk.Button(controls,text=text,command=fn).pack(side='left')
    ttk.Label(controls,textvariable=summary).pack(side='left',padx=8)
    ttk.Button(controls,text='キャンセル',command=close).pack(side='right')
    ttk.Button(controls,text='選択画像を表示',command=apply).pack(side='right')
    cv.bind('<ButtonPress-1>',press);cv.bind('<B1-Motion>',motion);cv.bind('<ButtonRelease-1>',release)
    cv.bind('<MouseWheel>',lambda e:cv.yview_scroll(-1 if e.delta>0 else 1,'units'))
    win.bind('<Escape>',lambda e:close());win.bind('<Control-a>',lambda e:bulk(True))
    win.bind('<Prior>',lambda e:change_page(-1));win.bind('<Next>',lambda e:change_page(1))
    win.protocol('WM_DELETE_WINDOW',close)
    render()
    return win
