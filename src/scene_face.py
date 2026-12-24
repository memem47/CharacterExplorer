"""Scene-only Impact Pack FaceDetailer workflow extension and original comparison."""
import copy

DEFAULTS={'face_enabled':False,'face_denoise':0.30,'face_model':'bbox/face_yolov8m.pt'}
BEFORE='9003'

def validate(s):
    v=s.get('face_enabled',False);d=s.get('face_denoise',.30);m=s.get('face_model',DEFAULTS['face_model'])
    if type(v) is not bool or type(d) not in (float,int) or not .05<=d<=.8 or not isinstance(m,str) or not m.startswith('bbox/') or not m.endswith('.pt'):
        raise ValueError('顔補正設定: denoise 0.05～0.80、bboxモデルを指定')

def extend(w,s,positive,negative):
    validate(s)
    if not s.get('face_enabled'):return w,None
    w=copy.deepcopy(w)
    if any(k in w for k in ('9001','9002','9003','9004','9005')):raise ValueError('FaceDetailer node ID collision')
    original=w['16']['inputs']['images'];sampler=w['14']['inputs']
    w['9001']={'class_type':'UltralyticsDetectorProvider','inputs':{'model_name':s['face_model']}}
    w['9004']={'class_type':'CLIPTextEncode','inputs':{'clip':['17',1],'text':positive}}
    w['9005']={'class_type':'CLIPTextEncode','inputs':{'clip':['17',1],'text':negative}}
    w['9002']={'class_type':'FaceDetailer','inputs':dict(image=original,model=['17',0],clip=['17',1],vae=['17',2],guide_size=512,guide_size_for=True,max_size=768,seed=sampler['seed'],steps=20,cfg=sampler['cfg'],sampler_name=sampler['sampler_name'],scheduler=sampler['scheduler'],positive=['9004',0],negative=['9005',0],denoise=s['face_denoise'],feather=8,noise_mask=True,force_inpaint=True,bbox_threshold=.45,bbox_dilation=10,bbox_crop_factor=2.5,sam_detection_hint='center-1',sam_dilation=0,sam_threshold=.93,sam_bbox_expansion=0,sam_mask_hint_threshold=.7,sam_mask_hint_use_negative='False',drop_size=10,bbox_detector=['9001',0],wildcard='',cycle=1)}
    w[BEFORE]={'class_type':'PreviewImage','inputs':{'images':original}}
    w['16']['inputs']['images']=['9002',0]
    return w,dict(enabled=True,denoise=s['face_denoise'],model=s['face_model'],before_node=BEFORE)

def preflight(server,s):
    if not s.get('face_enabled'):return
    import engine
    for node in ('FaceDetailer','UltralyticsDetectorProvider'):
        result=engine.request(server,'/object_info/'+node)
        if node not in result:raise ValueError('ComfyUIに '+node+' がありません。Impact Pack / Impact Subpackを導入してください')
        if node=='UltralyticsDetectorProvider':
            choices=result[node]['input']['required']['model_name'][0]
            if s['face_model'] not in choices:raise ValueError('顔検出モデルがありません: '+s['face_model'])

def compare(parent,path,meta):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from PIL import ImageTk
    import private_png
    before=meta.get('face_before')
    if before!=path.stem+'.before.png':
        messagebox.showinfo('顔補正比較','補正前画像が保存されていません',parent=parent);return
    try:
        a=private_png.open_image(path.parent/before).convert('RGB')
        b=private_png.open_image(path.parent/meta['image']).convert('RGB')
    except (OSError,ValueError) as exc:messagebox.showerror('比較',str(exc),parent=parent);return
    win=tk.Toplevel(parent);win.title('FaceDetailer 補正前 / 補正後');win.geometry('1200x760')
    photos=[];labels=[]
    for i,title in enumerate(('補正前','補正後')):
        f=ttk.Frame(win);f.grid(row=0,column=i,sticky='nsew');win.columnconfigure(i,weight=1)
        ttk.Label(f,text=title).pack();label=ttk.Label(f,anchor='center');label.pack(fill='both',expand=True);labels.append(label)
    win.rowconfigure(0,weight=1)
    zoom=tk.DoubleVar(value=1)
    canvases=[]
    for label,im in zip(labels,(a,b)):
        label.pack_forget()
        cv=tk.Canvas(label.master,highlightthickness=0);cv.pack(fill='both',expand=True);canvases.append(cv)
        cv.bind('<ButtonPress-1>',lambda e,c=cv:c.scan_mark(e.x,e.y))
        cv.bind('<B1-Motion>',lambda e,c=cv:c.scan_dragto(e.x,e.y,gain=1))
    def draw(*_):
        photos.clear()
        for cv,im in zip(canvases,(a,b)):
            copy_im=im.copy();ratio=min(max(1,cv.winfo_width())/im.width,max(1,cv.winfo_height())/im.height)*zoom.get()
            copy_im=copy_im.resize((max(1,round(im.width*ratio)),max(1,round(im.height*ratio))))
            photo=ImageTk.PhotoImage(copy_im);photos.append(photo);cv.delete('all')
            cv.create_image(0,0,anchor='nw',image=photo);cv.configure(scrollregion=(0,0,photo.width(),photo.height()))
    ttk.Scale(win,from_=1,to=4,variable=zoom,command=draw).grid(row=1,column=0,columnspan=2,sticky='ew')
    win.bind('<Configure>',lambda e:draw() if e.widget is win else None);win.after_idle(draw)
