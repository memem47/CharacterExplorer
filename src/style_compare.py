"""Linked image views: normalized view centers and viewport-only rendering."""
import private_png
import math
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk

LEVELS=(25,50,75,100,125,150,200,300,400,600,800,1200,1600,2400,3200)

def geometry(size, viewport, zoom, center):
    w,h=size;vw,vh=viewport
    scale=min(vw/w,vh/h)*zoom/100
    sw,sh=w*scale,h*scale
    # Keep the image inside the viewport when smaller, and clamp pan at edges.
    x=(vw-sw)/2 if sw<=vw else min(0,max(vw-sw,vw/2-center[0]*sw))
    y=(vh-sh)/2 if sh<=vh else min(0,max(vh-sh,vh/2-center[1]*sh))
    return x,y,sw,sh

def point_at(size,viewport,zoom,center,point):
    x,y,w,h=geometry(size,viewport,zoom,center)
    return ((point[0]-x)/w,(point[1]-y)/h)

def center_for_point(size,viewport,zoom,point,uv):
    x,y,w,h=geometry(size,viewport,zoom,(.5,.5))
    vw,vh=viewport
    cx=.5 if w<=vw else uv[0]+(vw/2-point[0])/w
    cy=.5 if h<=vh else uv[1]+(vh/2-point[1])/h
    return clamp_center(size,viewport,zoom,(cx,cy))

def clamp_center(size,viewport,zoom,center):
    x,y,w,h=geometry(size,viewport,zoom,center)
    return ((viewport[0]/2-x)/w,(viewport[1]/2-y)/h)

class Pane(ttk.Frame):
    def __init__(self,parent,path,title,changed,compact=False):
        super().__init__(parent)
        with private_png.open_image(path) as im:self.image=im.convert('RGB')
        self.zoom=100;self.center=(.5,.5);self.changed=changed;self.job=None;self.drag=None
        self.caption=tk.StringVar()
        self.title=title
        if not compact:
            ttk.Label(self,textvariable=self.caption).pack(fill='x')
            bar=ttk.Frame(self);bar.pack(fill='x')
            for label,fn in [('−',lambda:self.adjust(-1)),('+',lambda:self.adjust(1)),('全体',self.reset)]:
                ttk.Button(bar,text=label,command=fn,width=5).pack(side='left')
        self.cv=tk.Canvas(self,bg='#252525',highlightthickness=0,width=250 if compact else 1,height=300 if compact else 1)
        self.cv.pack(fill='both',expand=not compact)
        self.cv.bind('<Configure>',lambda e:self.schedule())
        self.cv.bind('<MouseWheel>',self.wheel)
        self.cv.bind('<ButtonPress-1>',self.press)
        self.cv.bind('<B1-Motion>',self.move)
        self.cv.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None))
        self.cv.bind('<Double-Button-1>',lambda e:self.reset())
        self.bind('<Destroy>',self.destroyed)
        self.schedule()
    def viewport(self):
        return max(1,self.cv.winfo_width()),max(1,self.cv.winfo_height())
    def destroyed(self,e):
        if e.widget is self and self.job is not None:
            self.after_cancel(self.job);self.job=None
    def schedule(self):
        if self.job is None:self.job=self.after_idle(self.draw)
    def set_view(self,zoom,center):
        self.zoom=zoom;self.center=center;self.schedule()
    def adjust(self,d,point=None):
        vp=self.viewport();point=point or (vp[0]/2,vp[1]/2)
        uv=point_at(self.image.size,vp,self.zoom,self.center,point)
        level=LEVELS[max(0,min(len(LEVELS)-1,LEVELS.index(self.zoom)+d))]
        self.set_view(level,center_for_point(self.image.size,vp,level,point,uv))
        self.changed(self)
    def wheel(self,e):
        self.adjust(1 if e.delta>0 else -1,(e.x,e.y));return 'break'
    def reset(self):
        self.set_view(100,(.5,.5));self.changed(self)
    def press(self,e):
        self.drag=(e.x,e.y,clamp_center(self.image.size,self.viewport(),self.zoom,self.center))
    def move(self,e):
        if self.drag is None:return
        x,y,c=self.drag;vp=self.viewport()
        _,_,w,h=geometry(self.image.size,vp,self.zoom,c)
        self.center=clamp_center(self.image.size,vp,self.zoom,(c[0]-(e.x-x)/w,c[1]-(e.y-y)/h))
        self.schedule();self.changed(self)
    def draw(self):
        self.job=None;vw,vh=self.viewport()
        x,y,w,h=geometry(self.image.size,(vw,vh),self.zoom,self.center)
        l=max(0,math.ceil(x));t=max(0,math.ceil(y))
        r=min(vw,math.floor(x+w));b=min(vh,math.floor(y+h))
        self.cv.delete('all')
        self.caption.set(f'{self.title} | {self.zoom}% | {self.image.width}×{self.image.height}')
        if r<=l or b<=t:return
        iw,ih=self.image.size
        box=(max(0,(l-x)/w*iw),max(0,(t-y)/h*ih),min(iw,(r-x)/w*iw),min(ih,(b-y)/h*ih))
        tile=self.image.resize((r-l,b-t),Image.Resampling.LANCZOS,box=box)
        self.photo=ImageTk.PhotoImage(tile,master=self.cv)
        self.cv.create_image(l,t,anchor='nw',image=self.photo)

class LinkedViews:
    """One shared view state, also applied to images arriving later."""
    def __init__(self,on_change=None):
        self.panes=[];self.zoom=100;self.center=(.5,.5);self.on_change=on_change
    def add(self,pane):
        self.panes.append(pane);pane.set_view(self.zoom,self.center)
    def clear(self):
        self.panes.clear()
    def changed(self,source):
        self.set_view(source.zoom,source.center)
    def set_view(self,zoom,center):
        self.zoom=zoom;self.center=center
        for pane in self.panes:pane.set_view(zoom,center)
        if self.on_change:self.on_change(zoom)
    def reset(self):
        self.set_view(100,(.5,.5))
    def adjust(self,d):
        i=max(0,min(len(LEVELS)-1,LEVELS.index(self.zoom)+d))
        self.set_view(LEVELS[i],self.center)
