"""Scrollable synchronized preview, with asynchronous in-memory pixel conversion."""
import private_png
import tkinter as tk
from tkinter import ttk
import queue
import threading
from collections import OrderedDict
import pixel_export
import pixel_filters

ZOOM_LEVELS=(25,50,75,100,125,150,200,300,400,600,800,1200,1600,2400,3200)

def fit_size(size,viewport,zoom=1.0,integer=False,max_dimension=4096):
    w,h=size;vw,vh=viewport
    factor=min(max(1,vw)/w,max(1,vh)/h)*zoom
    if integer and factor>=1:factor=max(1,int(factor))
    if max_dimension is not None:factor=min(factor,max_dimension/max(w,h))
    return max(1,round(w*factor)),max(1,round(h*factor))

def visible_region(size,viewport,offset):
    """Canvas-space image bounds and visible rectangle, without a full zoomed bitmap."""
    w,h=size;vw,vh=viewport;ox,oy=offset
    x=max(0,(vw-w)//2);y=max(0,(vh-h)//2)
    l=max(x,int(ox));t=max(y,int(oy))
    r=min(x+w,int(ox)+vw+2);b=min(y+h,int(oy)+vh+2)
    if r<=l or b<=t:return None
    return (l,t,r,b),((l-x)/w,(t-y)/h,(r-x)/w,(b-y)/h)

def anchor_fraction(size,viewport,offset,point):
    """Normalized image coordinate under a viewport-local pointer."""
    return tuple(max(0,min(1,(o+p-max(0,(v-w)//2))/w))
                 for w,v,o,p in zip(size,viewport,offset,point))

def anchor_offset(size,viewport,point,anchor):
    """Scroll origin keeping the image coordinate under the pointer, within bounds."""
    return tuple(max(0,min(max(0,w-v),u*w+max(0,(v-w)//2)-p))
                 for w,v,p,u in zip(size,viewport,point,anchor))

class Preview(ttk.Frame):
    def __init__(self,parent,controls_parent=None):
        super().__init__(parent)
        self.path=None;self.token=0;self.original=None;self.sprite=None
        self.refs=[];self.cache=OrderedDict();self.pending=None;self.busy=False
        self.events=queue.Queue();self.resize_job=None;self.closed=False
        self.zoom=tk.StringVar(value='100%');self.enabled=tk.BooleanVar(value=True)
        self.grid_size=tk.StringVar(value='64×96');self.colors=tk.StringVar(value='32');self.method=tk.StringVar(value='標準');self.strength=tk.StringVar(value='50')
        sidebar=controls_parent if controls_parent is not None else self
        controls=ttk.Frame(sidebar);controls.pack(fill='x')
        ttk.Label(controls,text='倍率').pack(side='left')
        for label,fn in [('−',lambda:self.adjust(-1)),('+',lambda:self.adjust(1)),('全体',self.reset)]:
            ttk.Button(controls,text=label,width=4,command=fn).pack(side='left')
        ttk.Label(controls,textvariable=self.zoom).pack(side='left',padx=3)
        ttk.Checkbutton(controls,text='ドット絵',variable=self.enabled,command=self.toggle).pack(side='left')
        settings=ttk.Frame(sidebar);settings.pack(fill='x')
        for var,values,width in [(self.grid_size,('32×48','48×64','64×64','64×96','96×128','128×192'),9),(self.colors,('8','16','32','64','128','256'),5)]:
            b=ttk.Combobox(settings,textvariable=var,values=values,state='readonly',width=width);b.pack(side='left');b.bind('<<ComboboxSelected>>',lambda e:self.reload())
        ttk.Label(settings,text='解像度/色数').pack(side='left')
        filters=ttk.Frame(sidebar);filters.pack(fill='x')
        for var,values,width in [(self.method,tuple(pixel_filters.METHODS.values()),14),(self.strength,('0','25','50','75','100'),5)]:
            b=ttk.Combobox(filters,textvariable=var,values=values,state='readonly',width=width);b.pack(side='left');b.bind('<<ComboboxSelected>>',lambda e:self.reload())
        ttk.Label(filters,text='強度').pack(side='left')
        self.status=ttk.Label(sidebar,text='',wraplength=260);self.status.pack(fill='x')
        self.panes=ttk.Frame(self);self.panes.pack(fill='both',expand=True)
        self.sprite_pane=ttk.Frame(sidebar);self.sprite_pane.pack(fill='both',expand=True)
        self.canvases=[];self.original_photo=None;self.original_size=None;self.tile_job=None;self.display_sizes={}
        for i,title in enumerate(('元画像','ドット絵')):
            host=self.panes if i==0 else self.sprite_pane
            frame=ttk.Frame(host);frame.pack(fill='both',expand=True)
            ttk.Label(frame,text=title).grid(row=0,column=0,sticky='w')
            cv=tk.Canvas(frame,width=1,height=1,highlightthickness=0)
            cv.grid(row=1,column=0,sticky='nsew')
            ys=ttk.Scrollbar(frame,command=cv.yview);ys.grid(row=1,column=1,sticky='ns')
            xs=ttk.Scrollbar(frame,orient='horizontal',command=cv.xview);xs.grid(row=2,column=0,sticky='ew')
            if i==0:
                cv.configure(xscrollcommand=lambda *args,b=xs:(b.set(*args),self.schedule_tile()),yscrollcommand=lambda *args,b=ys:(b.set(*args),self.schedule_tile()))
            else:cv.configure(xscrollcommand=xs.set,yscrollcommand=ys.set)
            frame.rowconfigure(1,weight=1);frame.columnconfigure(0,weight=1)
            cv.bind('<Configure>',self.schedule_draw)
            cv.bind('<MouseWheel>',lambda e:self.wheel(e))
            cv.bind('<ButtonPress-1>',lambda e,c=cv:c.scan_mark(e.x,e.y))
            cv.bind('<B1-Motion>',lambda e,c=cv:c.scan_dragto(e.x,e.y,gain=1))
            self.canvases.append(cv)
        self.bind('<Destroy>',self.destroyed)
        self.after(50,self.poll)
    def destroyed(self,event):
        if event.widget is self:self.closed=True
    def wheel(self,event):
        if event.delta:self.adjust(1 if event.delta>0 else -1,event.widget,(event.x,event.y))
        return 'break'
    def adjust(self,d,source=None,point=None):
        levels=ZOOM_LEVELS
        current=int(self.zoom.get()[:-1]);idx=levels.index(current)
        target=levels[max(0,min(len(levels)-1,idx+d))]
        if target==current:return
        anchors={}
        for cv in self.canvases:
            size=self.display_sizes.get(cv)
            if size is None:continue
            vp=(max(1,cv.winfo_width()),max(1,cv.winfo_height()))
            p=point if cv is source else (vp[0]/2,vp[1]/2)
            anchors[cv]=(p,anchor_fraction(size,vp,(cv.canvasx(0),cv.canvasy(0)),p))
        self.zoom.set(str(target)+'%');self.draw(anchors)

    def reset(self):
        self.zoom.set('100%');self.draw()
    def toggle(self):
        if self.enabled.get():self.sprite_pane.pack(fill='both',expand=True)
        else:self.sprite_pane.pack_forget()
        self.reload()
    def set_image(self,path,kind='character'):
        if path==self.path and path is not None:return
        self.path=path
        if path is not None:self.grid_size.set('64×96' if kind=='character' else '64×64') if not hasattr(self,'last_kind') or self.last_kind!=kind else None
        self.last_kind=kind;self.reload()
    def export_options(self):
        w,h=map(int,self.grid_size.get().split('×'))
        return dict(width=w,height=h,colors=int(self.colors.get()),method=next(k for k,v in pixel_filters.METHODS.items() if v==self.method.get()),strength=int(self.strength.get()))
    def reload(self):
        self.token+=1;self.original=None;self.sprite=None;self.pending=None
        self.draw()
        if self.path is None:self.status.configure(text='');return
        try:
            from PIL import Image
        except ImportError:
            self.status.configure(text='Pillow未導入: python -m pip install Pillow')
            try:self.original=tk.PhotoImage(data=private_png.tk_data(self.path));self.draw()
            except tk.TclError:pass
            return
        try:
            stat=self.path.stat();w,h=map(int,self.grid_size.get().split('×'))
            opt=self.export_options()
            key=(str(self.path),stat.st_mtime_ns,stat.st_size,w,h,opt['colors'],opt['method'],opt['strength'],self.enabled.get())
        except (OSError,ValueError) as e:self.status.configure(text=str(e));return
        if key in self.cache:
            self.cache.move_to_end(key);self.original,self.sprite,info=self.cache[key];self.status.configure(text=info);self.draw();return
        self.pending=(self.token,self.path,key)
        self.status.configure(text='プレビュー変換中…');self.start_pending()
    def start_pending(self):
        if self.busy or self.pending is None:return
        token,path,key=self.pending;self.pending=None;self.busy=True
        def work():
            try:
                from PIL import Image
                with private_png.open_image(path) as im:original=im.convert('RGBA')
                sprite=None;info=''
                if key[-1]:
                    try:
                        sprite,_,meta=pixel_export.convert(path,key[3],key[4],key[5],1,method=key[6],strength=key[7])
                        info=f"ドット絵 {key[3]}×{key[4]} / {meta['actual_colors']}色"
                    except (ValueError,OSError,RuntimeError) as e:info='ドット絵変換不可: '+str(e)
                self.events.put((token,key,original,sprite,info))
            except Exception as e:self.events.put((token,key,None,None,'読込エラー: '+str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        if self.closed:return
        try:
            token,key,original,sprite,info=self.events.get_nowait()
            self.busy=False
            if original is not None:
                self.cache[key]=(original,sprite,info)
                while len(self.cache)>2:self.cache.popitem(last=False)
            if token==self.token:
                self.original,self.sprite=original,sprite;self.status.configure(text=info);self.draw()
            self.start_pending()
        except queue.Empty:pass
        self.after(50,self.poll)
    def schedule_draw(self,event=None):
        if self.resize_job is not None:self.after_cancel(self.resize_job)
        self.resize_job=self.after(80,self.draw)
    def schedule_tile(self):
        if self.closed or self.tile_job is not None:return
        self.tile_job=self.after_idle(self.draw_tile)
    def draw_tile(self):
        self.tile_job=None
        if self.closed or self.original_size is None or self.original is None or isinstance(self.original,tk.PhotoImage):return
        from PIL import Image,ImageTk
        cv=self.canvases[0]
        viewport=(max(1,cv.winfo_width()),max(1,cv.winfo_height()))
        region=visible_region(self.original_size,viewport,(cv.canvasx(0),cv.canvasy(0)))
        cv.delete('original_tile')
        if region is None:return
        (l,t,r,b),(u0,v0,u1,v1)=region
        w,h=self.original.size
        tile=self.original.resize((r-l,b-t),Image.Resampling.LANCZOS,box=(max(0,u0*w),max(0,v0*h),min(w,u1*w),min(h,v1*h)))
        self.original_photo=ImageTk.PhotoImage(tile,master=cv)
        cv.create_image(l,t,image=self.original_photo,anchor='nw',tags='original_tile')
    def draw(self,anchors=None):
        if self.resize_job is not None:self.after_cancel(self.resize_job);self.resize_job=None
        self.refs=[];self.original_photo=None;self.original_size=None;self.display_sizes.clear()
        zoom=int(self.zoom.get()[:-1])/100
        for i,(cv,im) in enumerate(zip(self.canvases,(self.original,self.sprite))):
            cv.delete('all')
            vw,vh=max(1,cv.winfo_width()),max(1,cv.winfo_height())
            if im is None:cv.configure(scrollregion=(0,0,vw,vh));continue
            if isinstance(im,tk.PhotoImage):
                factor=max(1,int(max(im.width()/vw,im.height()/vh)/zoom+.999))
                photo=im.subsample(factor,factor)
            elif i==0:
                self.original_size=fit_size(im.size,(vw,vh),zoom,max_dimension=None)
                w,h=self.original_size
                cv.configure(scrollregion=(0,0,max(vw,w),max(vh,h)))
                self.position_view(cv,(w,h),(vw,vh),zoom,anchors)
                self.schedule_tile();continue
            else:
                from PIL import Image,ImageTk
                size=fit_size(im.size,(vw,vh if i==0 else min(vh,max(1,self.canvases[0].winfo_height()//3))),zoom,integer=i==1)
                photo=ImageTk.PhotoImage(im.resize(size,Image.Resampling.NEAREST if i else Image.Resampling.LANCZOS),master=cv)
            self.refs.append(photo)
            w,h=photo.width(),photo.height()
            cv.create_image(max(0,(vw-w)//2),max(0,(vh-h)//2),image=photo,anchor='nw')
            cv.configure(scrollregion=(0,0,max(vw,w),max(vh,h)))
            self.position_view(cv,(w,h),(vw,vh),zoom,anchors)

    def position_view(self,cv,size,viewport,zoom,anchors):
        self.display_sizes[cv]=size
        if anchors and cv in anchors:
            point,anchor=anchors[cv]
            x,y=anchor_offset(size,viewport,point,anchor)
            cv.xview_moveto(x/max(size[0],viewport[0]))
            cv.yview_moveto(y/max(size[1],viewport[1]))
        elif zoom==1:
            cv.xview_moveto(0);cv.yview_moveto(0)
