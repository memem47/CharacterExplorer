"""Dedicated side-by-side LoRA review; no generation metadata panel."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from PIL import Image,ImageTk
import private_png
import lora_dataset as ds
from gallery_preview import fit_size,visible_region,anchor_fraction,anchor_offset,ZOOM_LEVELS

SIZE=24
COLS=3
CRITERIA=(
    '最優先：同一人物に見える（顔立ち・目・髪型・髪色・体形が一致）',
    '手指・手足・武器に大きな破綻がない。指定構図・姿勢に合う。顔や必要部位が明瞭。',
    '衣装・表情・視点の多様性を確保。ほぼ同じ画像は重複採用しない。美しさより同一性を優先。'
)

def page_rows(rows,page):
    pages=max(1,(len(rows)+SIZE-1)//SIZE)
    page=page%pages
    return rows[page*SIZE:(page+1)*SIZE],page,pages

class ZoomPan(ttk.Frame):
    def __init__(self,parent):
        super().__init__(parent)
        self.original=None;self.photo=None;self.size=None;self.zoom=100;self.job=None
        controls=ttk.Frame(self);controls.pack(fill='x')
        self.label=ttk.Label(controls,text='100%');self.label.pack(side='right')
        for title,fn in [('−',lambda:self.adjust(-1)),('＋',lambda:self.adjust(1)),('全体',self.reset)]:
            ttk.Button(controls,text=title,width=5,command=fn).pack(side='left')
        host=ttk.Frame(self);host.pack(fill='both',expand=True)
        host.columnconfigure(0,weight=1);host.rowconfigure(0,weight=1)
        cv=tk.Canvas(host,width=1,height=1,background='#303030',highlightthickness=0)
        self.cv=cv;cv.grid(row=0,column=0,sticky='nsew')
        xs=ttk.Scrollbar(host,orient='horizontal',command=cv.xview);xs.grid(row=1,column=0,sticky='ew')
        ys=ttk.Scrollbar(host,command=cv.yview);ys.grid(row=0,column=1,sticky='ns')
        cv.configure(xscrollcommand=lambda *a:(xs.set(*a),self.schedule()),yscrollcommand=lambda *a:(ys.set(*a),self.schedule()))
        cv.bind('<Configure>',lambda e:self.layout())
        cv.bind('<MouseWheel>',self.wheel)
        cv.bind('<ButtonPress-1>',lambda e:cv.scan_mark(e.x,e.y))
        cv.bind('<B1-Motion>',lambda e:cv.scan_dragto(e.x,e.y,gain=1))
        cv.bind('<Double-Button-1>',lambda e:self.reset())
        self.bind('<Destroy>',self.destroyed,add='+')
    def destroyed(self,event):
        if event.widget is self and self.job is not None:
            self.after_cancel(self.job);self.job=None
    def viewport(self):
        return max(1,self.cv.winfo_width()),max(1,self.cv.winfo_height())
    def offset(self):
        return self.cv.canvasx(0),self.cv.canvasy(0)
    def set_image(self,path):
        self.original=None;self.size=None;self.photo=None;self.cv.delete('all')
        if path is not None:
            try:
                with private_png.open_image(path) as im:self.original=im.convert('RGB')
            except Exception as exc:
                self.cv.create_text(8,8,text='読込不可: '+str(exc),anchor='nw',fill='white',width=300)
                return
        self.reset()
    def reset(self):
        self.zoom=100;self.layout()
        self.cv.xview_moveto(0);self.cv.yview_moveto(0)
    def wheel(self,event):
        if event.delta:self.adjust(1 if event.delta>0 else -1,(event.x,event.y))
        return 'break'
    def adjust(self,delta,point=None):
        if self.original is None or self.size is None:return
        vp=self.viewport();point=point or (vp[0]/2,vp[1]/2)
        anchor=anchor_fraction(self.size,vp,self.offset(),point)
        idx=ZOOM_LEVELS.index(self.zoom)
        self.zoom=ZOOM_LEVELS[max(0,min(len(ZOOM_LEVELS)-1,idx+delta))]
        self.layout((point,anchor))
    def layout(self,anchor=None):
        self.label.configure(text=str(self.zoom)+'%')
        vp=self.viewport()
        if self.original is None:
            self.size=None;self.cv.configure(scrollregion=(0,0,*vp));return
        self.size=fit_size(self.original.size,vp,self.zoom/100,max_dimension=None)
        w,h=self.size;vw,vh=vp
        self.cv.configure(scrollregion=(0,0,max(w,vw),max(h,vh)))
        if anchor:
            point,fraction=anchor
            x,y=anchor_offset(self.size,vp,point,fraction)
            self.cv.xview_moveto(x/max(w,vw));self.cv.yview_moveto(y/max(h,vh))
        self.schedule()
    def schedule(self):
        if self.job is None:self.job=self.after_idle(self.draw)
    def draw(self):
        self.job=None
        if self.original is None or self.size is None:return
        region=visible_region(self.size,self.viewport(),self.offset())
        self.cv.delete('tile')
        if region is None:return
        (l,t,r,b),(u0,v0,u1,v1)=region;w,h=self.original.size
        tile=self.original.resize((r-l,b-t),Image.Resampling.LANCZOS,box=(max(0,u0*w),max(0,v0*h),min(w,u1*w),min(h,v1*h)))
        self.photo=ImageTk.PhotoImage(tile,master=self.cv)
        self.cv.create_image(l,t,image=self.photo,anchor='nw',tags='tile')

class Review:
    def __init__(self,parent,root,character):
        self.root=root;self.character=character;self.rows=[];self.page=0;self.slots=[None,None];self.tiles={};self.photos=[]
        self.win=tk.Toplevel(parent);self.win.title('LoRA採用評価 — '+character)
        self.win.geometry('1400x850');self.win.minsize(800,500)
        self.win.transient(parent.winfo_toplevel())
        self.active=tk.IntVar(master=self.win,value=1)
        self.filter=tk.StringVar(master=self.win,value='すべて')
        bar=ttk.Frame(self.win,padding=4);bar.pack(fill='x')
        self.summary=ttk.Label(bar);self.summary.pack(side='left',padx=4)
        for title,value in [('左 A に表示',0),('右 B に表示',1)]:
            ttk.Radiobutton(bar,text=title,variable=self.active,value=value).pack(side='left')
        box=ttk.Combobox(bar,textvariable=self.filter,values=('すべて','採用済み','未採用'),state='readonly',width=9)
        box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda e:self.change_filter())
        for title,fn in [('一覧更新',self.refresh),('左右入替',self.swap),('閉じる',self.win.destroy)]:
            ttk.Button(bar,text=title,command=fn).pack(side='right')
        bottom=ttk.Frame(self.win,padding=5);bottom.pack(side='bottom',fill='x')
        ttk.Label(bottom,text='LoRA採用基準',font=('TkDefaultFont',10,'bold')).pack(anchor='w')
        for line in CRITERIA:ttk.Label(bottom,text='・'+line,wraplength=780).pack(anchor='w')
        ttk.Label(bottom,text='サムネイルクリック：選択中の枠へ表示 / ホイール：拡大縮小 / ドラッグ：上下左右移動 / ダブルクリック：全体表示').pack(anchor='w')
        pan=ttk.Panedwindow(self.win,orient='horizontal');pan.pack(fill='both',expand=True)
        left=ttk.Frame(pan,width=275);pan.add(left,weight=0)
        nav=ttk.Frame(left);nav.pack(fill='x')
        ttk.Button(nav,text='前ページ',command=lambda:self.move_page(-1)).pack(side='left')
        ttk.Button(nav,text='次ページ',command=lambda:self.move_page(1)).pack(side='left')
        self.page_label=ttk.Label(nav);self.page_label.pack(side='left')
        self.canvas=tk.Canvas(left,width=270,highlightthickness=0)
        self.canvas.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(left,command=self.canvas.yview);scroll.pack(side='right',fill='y')
        self.canvas.configure(yscrollcommand=scroll.set)
        self.grid=ttk.Frame(self.canvas);wid=self.canvas.create_window((0,0),window=self.grid,anchor='nw')
        self.grid.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(wid,width=e.width))
        self.canvas.bind('<MouseWheel>',self.scroll)
        self.views=[];self.buttons=[];self.caption_buttons=[]
        for i,title in enumerate(('A 左画像','B 右画像')):
            frame=ttk.Frame(pan,width=450);pan.add(frame,weight=1)
            row=ttk.Frame(frame);row.pack(fill='x')
            ttk.Radiobutton(row,text=title,variable=self.active,value=i).pack(side='left')
            button=ttk.Button(row,text='採用',command=lambda i=i:self.toggle(i));button.pack(side='left');self.buttons.append(button)
            button=ttk.Button(row,text='キャプション',command=lambda i=i:self.edit_caption(i));button.pack(side='left');self.caption_buttons.append(button)
            ttk.Button(row,text='次候補',command=lambda i=i:self.next(i)).pack(side='right')
            view=ZoomPan(frame);view.pack(fill='both',expand=True);self.views.append(view)
        self.chosen={}
        self.refresh()
    def scroll(self,event):
        self.canvas.yview_scroll(-int(event.delta/120),'units');return 'break'
    def visible(self):
        mode=self.filter.get()
        return [(p,m) for p,m in self.rows if mode=='すべて' or (str(p) in self.chosen)==(mode=='採用済み')]
    def refresh(self):
        try:
            self.rows=ds.candidates(self.character,self.root);self.chosen=ds.load_selection(self.character,self.root)
        except Exception as exc:messagebox.showerror('LoRA候補',str(exc),parent=self.win);return
        current=dict(self.rows)
        for i,item in enumerate(self.slots):
            if item and item[0] not in current:self.assign(i,None)
        if not any(self.slots):
            for i,item in enumerate(self.rows[:2]):self.assign(i,item)
        self.render()
    def change_filter(self):
        self.page=0;self.render()
    def move_page(self,delta):
        self.page+=delta;self.render()
    def assign(self,i,item):
        self.slots[i]=item
        self.views[i].set_image(item[0].parent/item[1]['image'] if item else None)
        self.update_labels()
    def pick(self,item):
        self.assign(self.active.get(),item)
    def next(self,i):
        rows=self.visible()
        if not rows:return
        idx=next((j for j,item in enumerate(rows) if self.slots[i] and item[0]==self.slots[i][0]),-1)
        idx=(idx+1)%len(rows);self.assign(i,rows[idx]);self.page=idx//SIZE;self.render()
    def swap(self):
        a,b=self.slots;self.assign(0,b);self.assign(1,a);self.update_labels()
    def render(self):
        rows,self.page,pages=page_rows(self.visible(),self.page)
        for child in self.grid.winfo_children():child.destroy()
        self.tiles={};self.photos=[]
        for col in range(COLS):self.grid.columnconfigure(col,weight=1)
        for j,(p,m) in enumerate(rows):
            tile=ttk.Frame(self.grid,padding=3);tile.grid(row=j//COLS,column=j%COLS,sticky='nsew')
            holder=ttk.Frame(tile,width=81,height=98);holder.pack(fill='x');holder.pack_propagate(False)
            label=ttk.Label(holder,anchor='center');label.pack(fill='both',expand=True)
            try:
                with private_png.open_image(p.parent/m['image']) as im:
                    im.thumbnail((81,98));photo=ImageTk.PhotoImage(im.convert('RGBA'),master=self.win)
                self.photos.append(photo);label.configure(image=photo)
            except Exception:label.configure(text='読込不可')
            caption=ttk.Label(tile,anchor='center');caption.pack(fill='x')
            self.tiles[p]=(caption,m)
            for widget in (tile,holder,label,caption):
                widget.bind('<Button-1>',lambda e,item=(p,m):self.pick(item))
                widget.bind('<MouseWheel>',self.scroll)
        self.page_label.configure(text=f'{self.page+1}/{pages}')
        self.canvas.yview_moveto(0);self.update_labels()
    def update_labels(self):
        valid={str(p) for p,m in self.rows}
        self.summary.configure(text=f'{self.character} / 採用 {len(valid & self.chosen.keys())} / 候補 {len(self.rows)}')
        for i,item in enumerate(self.slots):
            adopted=item is not None and str(item[0]) in self.chosen
            self.buttons[i].configure(text='採用解除 ✓' if adopted else '採用',state='normal' if item else 'disabled')
            self.caption_buttons[i].configure(state='normal' if item else 'disabled')
        for p,(label,m) in self.tiles.items():
            sides=''.join('AB'[i] for i,item in enumerate(self.slots) if item and item[0]==p)
            label.configure(text=str(m.get('rating') or '-')+' ★'+(' ✓' if str(p) in self.chosen else '')+(' '+sides if sides else ''))
    def save(self,chosen):
        try:ds.save_selection(self.character,chosen,self.root)
        except Exception as exc:messagebox.showerror('LoRA採用',str(exc),parent=self.win);return
        self.chosen=chosen
        if self.filter.get()=='すべて':self.update_labels()
        else:self.render()
    def toggle(self,i):
        item=self.slots[i]
        if not item:return
        p,m=item;chosen=ds.load_selection(self.character,self.root);key=str(p)
        if key in chosen:chosen.pop(key)
        else:
            value=m.get('genes',{}).get('training_caption','')
            if not value.strip():
                self.edit_caption(i);return
            chosen[key]=value
        self.save(chosen)
    def edit_caption(self,i):
        item=self.slots[i]
        if not item:return
        p,m=item;chosen=ds.load_selection(self.character,self.root);key=str(p)
        value=simpledialog.askstring('キャプション','実画像に合わせて編集（トリガー不要）。保存すると採用します。',initialvalue=chosen.get(key,m.get('genes',{}).get('training_caption','')),parent=self.win)
        if value is not None and value.strip():
            chosen[key]=value.strip();self.save(chosen)

def open_window(parent,root,character):
    return Review(parent,root,character)
