"""Paged gallery with bounded thumbnail memory and local keyboard review."""
import private_png
import queue
import secrets
import threading
import tkinter as tk
from tkinter import ttk,messagebox
from collections import OrderedDict
import gallery_model as model
import gallery_search
import pixel_gui
import compare_gui
import gallery_preview
import slideshow
import image_delete
import character_library_gui

class Gallery:
    SIZE=24
    COLS=3
    def __init__(self,parent,root,catalog,rate,structure_enabled=False,default_kind='all'):
        self.root=root;self.catalog=catalog;self.rate=rate;self.folder=None;self.parent=parent
        self.items=[];self.filtered=[];self.page=0;self.index=0;self.cache=OrderedDict();self.refs=[];self.pins={}
        self.records={};self.stamps={};self.dirty=True
        self.scan_results=queue.Queue();self.scan_busy=False;self.scan_requested=True;self.scan_changes={};self.scope_version=0
        self.render_token=0;self.page_signature=None;self.shown_item=None
        self.tile_records={};self.thumb_pending={};self.thumb_job=None;self.visible=False
        self.random_seed=secrets.randbits(64)
        self.default_kind=default_kind
        self.training_character=None
        self.training_chosen={}
        self.rating=tk.StringVar(value='all');self.kind=tk.StringVar(value=default_kind);self.style=tk.StringVar(value='all');self.order=tk.StringVar(value='newest');self.query=tk.StringVar();self.auto=tk.BooleanVar(value=True)
        bar=ttk.Frame(parent);bar.pack(fill='x')
        for title,var,values in [('評価',self.rating,('all','unrated','1','2','3','4','5','4+','discard')),('生成対象',self.kind,('all','character','scene','sword','gun','shield','accessory')),('画風',self.style,('all','normal','chibi4','pixel')),('順序',self.order,('newest','oldest','rating','random'))]:
            ttk.Label(bar,text=title).pack(side='left')
            b=ttk.Combobox(bar,textvariable=var,values=values,state='readonly',width=9);b.pack(side='left',padx=2);b.bind('<<ComboboxSelected>>',self.apply_filter)
        ttk.Label(bar,text='自動更新').pack(side='right')
        search=ttk.Frame(parent);search.pack(fill='x')
        self.advanced_search=gallery_search.Search(parent,root,self.apply_filter,self.query)
        ttk.Button(search,text='通常表示に戻る',command=self.reset_view).pack(side='left')
        nav=ttk.Frame(parent);nav.pack(fill='x')
        ttk.Button(nav,text='前ページ',command=lambda:self.move_page(-1)).pack(side='left')
        ttk.Button(nav,text='次ページ',command=lambda:self.move_page(1)).pack(side='left')
        ttk.Button(nav,text='再シャッフル',command=self.shuffle_review).pack(side='left')
        ttk.Button(nav,text='連続再生',command=self.slideshow).pack(side='right')
        self.scope=ttk.Label(nav,text='全フォルダ');self.scope.pack(side='left',padx=4)
        self.count=ttk.Label(nav);self.count.pack(side='left',padx=8)
        self.training_bar=ttk.Frame(parent)
        self.training_bar.pack(fill='x')
        self.training_status=ttk.Label(self.training_bar,text='');self.training_status.pack(side='left',padx=4)
        self.training_toggle=ttk.Button(self.training_bar,text='LoRA採用／解除',command=self.toggle_training);self.training_toggle.pack(side='left')
        ttk.Button(self.training_bar,text='キャプション編集',command=self.edit_training_caption).pack(side='left')
        ttk.Button(self.training_bar,text='通常表示に戻る',command=self.reset_view).pack(side='left')
        self.training_bar.pack_forget()
        pan=ttk.Panedwindow(parent,orient='horizontal');pan.pack(fill='both',expand=True)
        left=ttk.Frame(pan,width=250);center=ttk.Frame(pan,width=520);right=ttk.Frame(pan,width=310)
        pan.add(left,weight=0);pan.add(center,weight=1);pan.add(right,weight=0)
        def initial_sash(event):
            if event.width>100:
                pan.sashpos(0,round(event.width*0.23));pan.sashpos(1,round(event.width*0.72));pan.unbind('<Configure>',sash_binding)
        sash_binding=pan.bind('<Configure>',initial_sash)
        self.canvas=tk.Canvas(left,highlightthickness=0,takefocus=True);self.canvas.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(left,command=self.canvas.yview);sb.pack(side='right',fill='y');self.canvas.configure(yscrollcommand=sb.set)
        self.grid=ttk.Frame(self.canvas);self.window=self.canvas.create_window((0,0),window=self.grid,anchor='nw')
        self.grid.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.window,width=e.width))
        self.canvas.bind('<MouseWheel>',lambda e:self.canvas.yview_scroll(-int(e.delta/120),'units'))
        info_frame=ttk.Frame(right);info_frame.pack(fill='x')
        # Expand the metadata viewport to fit the recorded settings, within available space.
        self.info=tk.Text(info_frame,height=18,width=32,wrap='word',state='disabled',font='TkDefaultFont')
        self.info.pack(side='left',fill='x',expand=True)
        self.info_parent=right
        self.info_fit_job=None
        right.bind('<Configure>',self.schedule_info_fit,add='+')
        self.info.bind('<Configure>',self.schedule_info_fit,add='+')
        info_scroll=ttk.Scrollbar(info_frame,command=self.info.yview);info_scroll.pack(side='right',fill='y');self.info.configure(yscrollcommand=info_scroll.set)
        buttons=ttk.Frame(right);buttons.pack(fill='x')
        for n in range(1,6):ttk.Button(buttons,text=str(n)+' ★',width=3,command=lambda n=n:self.score(n)).pack(side='left')
        row=ttk.Frame(right);row.pack(fill='x')
        ttk.Checkbutton(row,text='評価後に次へ',variable=self.auto).pack(side='left')
        ttk.Button(row,text='ドット絵変換',command=self.export).pack(side='right')
        ttk.Label(right,text='画像選択後：Delete 完全削除 / 矢印 移動',wraplength=260).pack(fill='x')
        actions=ttk.Frame(right);actions.pack(fill='x')
        self.pin_label=ttk.Button(actions,text='追加 (0/4)',command=self.pin);self.pin_label.pack(side='left')
        ttk.Button(actions,text='比較',command=self.compare).pack(side='left')
        ttk.Button(actions,text='解除',command=self.clear_pins).pack(side='left')
        ttk.Button(right,text='選択画像を削除 (Delete)',command=self.delete_selected).pack(fill='x')
        ttk.Button(search,text='絞込画像を検査',command=self.check).pack(side='left')
        ttk.Button(right,text='プロンプト詳細',command=self.prompt_details).pack(fill='x')
        ttk.Button(right,text='キャラクター名を付けて保存',command=self.save_character).pack(fill='x')
        if structure_enabled:
            ttk.Button(right,text='手・指・剣の不具合評価',command=self.structure_dialog).pack(fill='x')
            ttk.Button(right,text='画風実験・構造評価',command=lambda:self.structure_dialog(study=True)).pack(fill='x')
        self.preview=gallery_preview.Preview(center,controls_parent=right)
        self.preview.pack(fill='both',expand=True)
        self.canvas.bind('<KeyPress>',self.key)
        # Toplevel binding covers buttons/checkboxes after rating or focus changes;
        # editable fields and inactive/locked galleries are excluded.
        parent.winfo_toplevel().bind('<KeyPress>',self.rating_key,add='+')
        original=self.preview.canvases[0]
        original.configure(takefocus=True)
        original.bind('<ButtonPress-1>',lambda e:original.focus_set(),add='+')
        original.bind('<KeyPress>',self.original_key)
        for widget in (self.canvas,original):
            widget.bind('<KeyRelease-Delete>',self.release_delete)
            widget.bind('<FocusOut>',self.release_delete)
        self.delete_held=False
        self.refresh()
    def training_review(self,character):
        import lora_dataset as ds
        self.reset_view()
        self.training_character=character
        self.training_chosen=ds.load_selection(character,self.root)
        self.kind.set('all')
        self.training_bar.pack(fill='x',before=self.canvas.master.master)
        self.page_signature=None
        self.apply_filter()
        self.refresh()

    def training_filter(self,items):
        if self.training_character is None:return items
        import lora_dataset as ds
        return [(p,m) for p,m in items if ds.is_candidate(m,self.training_character)]

    def update_training_status(self):
        if self.training_character is None:return
        item=self.selected()
        key=str(item[0]) if item else None
        adopted=key in self.training_chosen
        self.training_status.configure(text='LoRA: '+self.training_character+' / 採用 '+str(sum(str(p) in self.training_chosen for p,m in self.items if m.get('genes',{}).get('character_name')==self.training_character))+'枚 / '+('採用済み' if adopted else '未採用'))
        self.training_toggle.configure(text='LoRA採用解除' if adopted else 'LoRA採用',state='normal' if item else 'disabled')

    def toggle_training(self):
        import lora_dataset as ds
        item=self.selected()
        if not item or self.training_character is None:return
        p,m=item;key=str(p)
        chosen=ds.load_selection(self.training_character,self.root)
        if key in chosen:chosen.pop(key)
        else:chosen[key]=m.get('genes',{}).get('training_caption','')
        try:ds.save_selection(self.training_character,chosen,self.root)
        except Exception as exc:messagebox.showerror('LoRA採用',str(exc),parent=self.parent);return
        self.training_chosen=chosen;self.page_signature=None;self.render();self.update_training_status()

    def edit_training_caption(self):
        from tkinter import simpledialog
        import lora_dataset as ds
        item=self.selected()
        if not item or self.training_character is None:return
        p,m=item;key=str(p)
        chosen=ds.load_selection(self.training_character,self.root)
        value=simpledialog.askstring('教師画像キャプション','実画像に合わせて編集（トリガー不要）。保存すると採用します。',initialvalue=chosen.get(key,m.get('genes',{}).get('training_caption','')),parent=self.parent)
        if value is None:return
        if not value.strip():messagebox.showerror('キャプション','空欄は保存できません',parent=self.parent);return
        chosen[key]=value.strip()
        try:ds.save_selection(self.training_character,chosen,self.root)
        except Exception as exc:messagebox.showerror('LoRA採用',str(exc),parent=self.parent);return
        self.training_chosen=chosen;self.page_signature=None;self.render();self.update_training_status()

    def slideshow(self):
        if not self.filtered:return
        def current_items():
            return self.training_filter(model.filter_items(self.records.items(),self.rating.get(),self.kind.get(),self.style.get(),self.query.get(),self.order.get(),stamps=self.stamps,random_seed=self.random_seed,**self.advanced_search.options()))
        def changed(path,meta):
            self.add_saved(path,meta,self.stamps.get(path,0))
        try:slideshow.open_viewer(self.canvas.winfo_toplevel(),list(self.filtered),self.index,self.rate,self.refresh,provider=current_items,on_change=changed,on_delete=self.delete_record)
        except ImportError:messagebox.showerror('連続再生','Pillowが必要です')
    def thumb(self,path,size):
        stat=path.stat();key=(str(path),stat.st_mtime_ns,stat.st_size,size)
        if key in self.cache:self.cache.move_to_end(key);return self.cache[key]
        try:
            from PIL import Image,ImageTk
            with private_png.open_image(path) as im:
                im.thumbnail(size);img=ImageTk.PhotoImage(im.convert('RGBA'),master=self.canvas)
        except ImportError:
            raw=tk.PhotoImage(data=private_png.tk_data(path),master=self.canvas)
            factor=max(1,(raw.width()+size[0]-1)//size[0],(raw.height()+size[1]-1)//size[1]);img=raw.subsample(factor,factor)
        self.cache[key]=img
        while len(self.cache)>64:self.cache.popitem(last=False)
        return img
    def selected(self):
        return self.filtered[self.index] if 0<=self.index<len(self.filtered) else None
    def set_scope(self,folder,name=None):
        self.folder=folder;self.scope.configure(text=name or '全フォルダ')
        self.clear_pins();self.cache.clear();self.items=[];self.filtered=[];self.index=0;self.page=0
        self.preview.set_image(None)
        self.page_signature=None
        for record in self.tile_records.values():record['tile'].destroy()
        self.tile_records.clear();self.thumb_pending.clear();self.tiles=[];self.shown_item=None
        self.scope_version+=1;self.records.clear();self.stamps.clear();self.scan_changes.clear();self.dirty=True
        self.refresh()
    def refresh(self):
        """Request a full reconciliation without reading the disk on the Tk thread."""
        self.scan_requested=True
        self.start_scan()
    def start_scan(self):
        if self.scan_busy or not self.scan_requested:return
        self.scan_requested=False;self.scan_busy=True;self.scan_changes={}
        folder=self.folder;version=self.scope_version
        def work():
            try:
                rows=self.catalog(folder) if folder is not None else self.catalog()
                stamps={}
                for p,m in rows:
                    try:stamps[p]=(p.parent/m['image']).stat().st_mtime_ns
                    except OSError:stamps[p]=0
                self.scan_results.put((version,rows,stamps,None))
            except Exception as exc:self.scan_results.put((version,[],{},str(exc)))
        threading.Thread(target=work,daemon=True,name='gallery-catalog').start()
    def add_saved(self,path,meta,stamp):
        if not path.is_file() or not (path.parent/meta['image']).is_file():return
        if self.folder is not None and not path.is_relative_to(self.folder.resolve()):return
        self.records[path]=meta;self.stamps[path]=stamp
        if self.scan_busy:self.scan_changes[path]=(meta,stamp)
        self.dirty=True
    def flush_updates(self,visible=True):
        self.visible=visible
        try:
            version,rows,stamps,error=self.scan_results.get_nowait()
        except queue.Empty:pass
        else:
            self.scan_busy=False
            if version==self.scope_version and error is None:
                self.records=dict(rows);self.stamps=stamps
                for p,(m,stamp) in self.scan_changes.items():
                    if m is None:self.records.pop(p,None);self.stamps.pop(p,None)
                    else:self.records[p]=m;self.stamps[p]=stamp
                self.dirty=True
            elif error is not None:print('Gallery catalog:',error,flush=True)
            self.scan_changes={}
            self.start_scan()
        if not visible:return
        if not self.dirty:
            self.schedule_thumbs();return
        self.dirty=False
        item=self.selected()
        scroll=self.canvas.yview()[0];info_scroll=self.info.yview()[0]
        self.items=list(self.records.items())
        old_token=self.render_token
        self.apply_filter(keep=item[0] if item else None)
        self.schedule_thumbs()
        if old_token!=self.render_token and item and self.selected() and self.selected()[0]==item[0]:
            token=self.render_token
            def restore():
                if token==self.render_token:
                    self.canvas.yview_moveto(scroll);self.info.yview_moveto(info_scroll)
            self.canvas.after_idle(restore)
    def reset_view(self):
        """Return to the application's normal unfiltered, newest-first view."""
        self.blind_review=False
        self.training_character=None;self.training_chosen={};self.training_bar.pack_forget();self.page_signature=None
        self.advanced_search.reset()
        self.rating.set('all')
        self.kind.set(self.default_kind)
        self.style.set('all')
        self.order.set('newest')
        if self.folder is not None:
            self.set_scope(None)
        else:
            self.apply_filter()
        self.canvas.focus_set()

    def shuffle_review(self):
        self.random_seed=secrets.randbits(64)
        self.order.set('random')
        self.apply_filter()

    def apply_filter(self,event=None,keep=None):
        self.advanced_search.update_models(self.items)
        self.filtered=self.training_filter(model.filter_items(self.items,self.rating.get(),self.kind.get(),self.style.get(),self.query.get(),self.order.get(),stamps=self.stamps,random_seed=self.random_seed,**self.advanced_search.options()))
        self.index=next((i for i,(p,m) in enumerate(self.filtered) if p==keep),0)
        self.page=self.index//self.SIZE;self.render()
    def move_page(self,delta):
        page=model.move_page_index(self.filtered,self.page,delta,self.SIZE)
        self.page=page;self.index=page*self.SIZE;self.render();self.canvas.focus_set()
    def render(self):
        page,self.page,pages=model.page_slice(self.filtered,self.page,self.SIZE)
        signature=tuple((p,m.get('image'),m.get('rating'),m.get('discard_candidate')) for p,m in page)
        self.count.configure(text=f'{len(self.filtered)}/{len(self.items)}枚 | {self.page+1}/{pages}ページ')
        self.update_training_status()
        if signature==self.page_signature:
            for i,tile in enumerate(self.tiles):tile.configure(relief='solid' if i==self.index%self.SIZE else 'flat')
            if self.selected()!=self.shown_item:self.show()
            self.schedule_thumbs()
            return
        self.page_signature=signature;self.render_token+=1
        needed={(p,m['image']) for p,m in page}
        for key in list(self.tile_records):
            if key not in needed:
                record=self.tile_records.pop(key);record['tile'].destroy()
                self.thumb_pending.pop(key,None)
        self.tiles=[]
        for col in range(self.COLS):self.grid.columnconfigure(col,weight=1)
        for i,(p,m) in enumerate(page):
            key=(p,m['image']);record=self.tile_records.get(key)
            if record is None:
                tile=ttk.Frame(self.grid,padding=3)
                holder=ttk.Frame(tile,width=81,height=98);holder.pack(fill='x');holder.pack_propagate(False)
                label=ttk.Label(holder,anchor='center');label.pack(fill='both',expand=True)
                caption=ttk.Label(tile,anchor='center');caption.pack(fill='x')
                record=dict(tile=tile,label=label,caption=caption,photo=None,index=i)
                self.tile_records[key]=record;self.thumb_pending[key]=p.parent/m['image']
                for widget in (tile,holder,label,caption):
                    widget.bind('<Button-1>',lambda e,r=record:self.choose(self.page*self.SIZE+r['index']))
                    widget.bind('<MouseWheel>',lambda e:self.canvas.yview_scroll(-int(e.delta/120),'units'))
            record['index']=i
            tile=record['tile'];tile.configure(relief='solid' if self.page*self.SIZE+i==self.index else 'flat')
            tile.grid(row=i//self.COLS,column=i%self.COLS,sticky='nsew');self.tiles.append(tile)
            record['caption'].configure(text=f"{m.get('rating') or '-'} ★"+(' D' if m.get('discard_candidate') else '')+(' ✓' if self.training_character is not None and str(p) in self.training_chosen else ''))
        self.canvas.yview_moveto(0)
        if self.selected()!=self.shown_item:self.show()
        self.schedule_thumbs()
    def schedule_thumbs(self):
        if self.visible and self.thumb_pending and self.thumb_job is None:
            self.thumb_job=self.canvas.after(10,self.load_next_thumb)
    def load_next_thumb(self):
        self.thumb_job=None
        if not self.visible or not self.thumb_pending:return
        key=next(iter(self.thumb_pending));path=self.thumb_pending.pop(key)
        record=self.tile_records.get(key)
        if record is not None:
            try:
                img=self.thumb(path,(81,98));record['photo']=img;record['label'].configure(image=img)
            except (OSError,ValueError,tk.TclError):record['label'].configure(text='読込不可')
        self.schedule_thumbs()
    def choose(self,index):
        if not 0<=index<len(self.filtered):return
        self.index=index
        if index//self.SIZE!=self.page:self.page=index//self.SIZE;self.render()
        else:
            for i,tile in enumerate(self.tiles):tile.configure(relief='solid' if i==index%self.SIZE else 'flat')
            self.show()
        self.canvas.focus_set()
    def show(self):
        self.update_training_status()
        item=self.selected();self.shown_item=None if item is None else (item[0],dict(item[1]))
        if not item:self.preview.set_image(None);self.set_info('該当画像なし');return
        p,m=item
        self.preview.set_image(p.parent/m['image'],m.get('asset_type','character'))
        if getattr(self,'blind_review',False) and m.get('study_experiment') in (12,13,14,15,16,17,18,19,20):
            self.set_info('ブラインド評価\n評価: '+str(m.get('rating') or '-')+'\n好みを数字キー1～5で評価してください。')
        else:self.set_info('\n'.join(model.info_lines(p,m)))
    def set_info(self,value):
        self.info.configure(state='normal');self.info.delete('1.0','end');self.info.insert('1.0',value);self.info.configure(state='disabled');self.info.yview_moveto(0)
        self.schedule_info_fit()
    def schedule_info_fit(self,event=None):
        if self.info_fit_job is None:self.info_fit_job=self.info.after_idle(self.fit_info)
    def fit_info(self):
        self.info_fit_job=None
        import tkinter.font as tkfont
        line=max(1,tkfont.Font(font=self.info.cget('font')).metrics('linespace'))
        # Reserve space for rating, comparison and pixel preview controls.
        available=max(8,(self.info_parent.winfo_height()-280)//line)
        count=self.info.count('1.0','end-1c','displaylines')
        needed=(int(count[0]) if count else 0)+1
        height=max(5,min(needed,available))
        if int(self.info.cget('height'))!=height:self.info.configure(height=height)
    def save_character(self):
        item=self.selected()
        if item:character_library_gui.save_image(self.canvas.winfo_toplevel(),item[1],self.root)
    def prompt_details(self):
        if getattr(self,'blind_review',False):
            messagebox.showinfo('ブラインド評価','通常表示に戻るとプロンプトを確認できます');return
        item=self.selected()
        if not item:return
        import json
        p,m=item;win=tk.Toplevel(self.canvas.winfo_toplevel());win.title('生成プロンプト詳細');win.geometry('800x650')
        content=tk.Text(win,wrap='word');content.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(win,command=content.yview);scroll.pack(side='right',fill='y');content.configure(yscrollcommand=scroll.set)
        content.insert('end',str(p)+'\n\nPositive Prompt\n'+m.get('positive_prompt','')+'\n\nNegative Prompt\n'+m.get('negative_prompt','')+'\n\n遺伝子\n'+json.dumps(m.get('genes',{}),ensure_ascii=False,indent=2));content.configure(state='disabled')
    def structure_dialog(self,study=False):
        if study:import study_structure as sr
        else:import structure_review as sr
        item=self.selected()
        if not item:return
        p,m=item
        if study and m.get('study_experiment') not in (10,11,12,13,14,15,16,17,18,19,20):
            messagebox.showinfo('構造評価','対応する画風・姿勢比較の画像を選択してください');return
        d=tk.Toplevel(self.canvas.winfo_toplevel());d.title('画風実験・構造評価' if study else '手・指・剣の評価')
        d.transient(self.canvas.winfo_toplevel())
        values=sr.normalize(m.get('study_structure_review'),m.get('study_experiment')) if study else sr.normalize(m.get('structure_review'));variables={}
        ttk.Label(d,text='見えない部位・判断できない項目は判定不能。').grid(row=0,column=0,columnspan=4,padx=8,pady=6)
        for i,(k,label) in enumerate((sr.items(m.get('study_experiment')) if study else sr.ITEMS).items(),1):
            v=tk.StringVar(master=d,value=values[k]);variables[k]=v
            ttk.Label(d,text=label).grid(row=i,column=0,sticky='w',padx=6,pady=4)
            for j,(name,state) in enumerate((('正常','ok'),('異常','bad'),('判定不能','unknown')),1):
                ttk.Radiobutton(d,text=name,variable=v,value=state).grid(row=i,column=j,sticky='w',padx=4)
        def save(advance=False):
            try:updated=sr.save(p,{k:v.get() for k,v in variables.items()})
            except Exception as exc:messagebox.showerror('評価',str(exc),parent=d);return
            m.update(updated);self.records[p]=m
            if self.scan_busy:self.scan_changes[p]=(m,self.stamps.get(p,0))
            d.destroy()
            if advance:
                self.index=min(self.index+1,len(self.filtered)-1);self.page=self.index//self.SIZE;self.render()
                if self.selected() and self.selected()[0]!=p:self.structure_dialog(study=study)
            else:self.show()
        button_row=len(sr.items(m.get('study_experiment')) if study else sr.ITEMS)+2
        ttk.Button(d,text='保存',command=save).grid(row=button_row,column=1,pady=8)
        ttk.Button(d,text='保存して次へ',command=lambda:save(True)).grid(row=button_row,column=2,pady=8)
        ttk.Button(d,text='取消',command=d.destroy).grid(row=button_row,column=3,pady=8)
    def score(self,n):
        item=self.selected()
        if not item:return
        p,m=item;old_index=self.index
        try:self.rate(p,n)
        except Exception as e:messagebox.showerror('評価エラー',str(e));return
        m['rating']=n
        self.records[p]=m
        if self.scan_busy:self.scan_changes[p]=(m,self.stamps.get(p,0))
        self.filtered=self.training_filter(model.filter_items(self.items,self.rating.get(),self.kind.get(),self.style.get(),self.query.get(),self.order.get(),stamps=self.stamps,random_seed=self.random_seed,**self.advanced_search.options()))
        new_index=next((i for i,(q,_) in enumerate(self.filtered) if q==p),None)
        target=(old_index if new_index is None else new_index+int(self.auto.get()))
        self.index=max(0,min(target,len(self.filtered)-1));self.page=self.index//self.SIZE;self.render();self.canvas.focus_set()
    def delete_record(self,p):
        p=p.resolve()
        warnings=image_delete.delete_pair(p,self.root)
        old_index=next((i for i,(q,_) in enumerate(self.filtered) if q==p),self.index)
        self.records.pop(p,None);self.stamps.pop(p,None)
        if self.scan_busy:self.scan_changes[p]=(None,0)
        self.pins.pop(p,None);self.pin_label.configure(text=f'追加/解除 ({len(self.pins)}/4)')
        self.items=list(self.records.items())
        self.filtered=[(q,m) for q,m in self.filtered if q!=p]
        self.index=min(old_index,max(0,len(self.filtered)-1));self.page=self.index//self.SIZE
        self.render()
        if warnings:messagebox.showwarning('削除後の一時ファイル', '\n'.join(warnings))
    def delete_selected(self):
        item=self.selected()
        if item:
            try:self.delete_record(item[0])
            except Exception as exc:messagebox.showerror('削除エラー',str(exc),parent=self.canvas.winfo_toplevel())
    def release_delete(self,event=None):
        self.delete_held=False
    def delete_key(self,event):
        if not self.delete_held:
            self.delete_held=True
            self.delete_selected()
        return 'break'
    def original_key(self,event):
        key=event.keysym
        if key=='Delete':return self.delete_key(event)
        delta={'Left':-1,'Up':-1,'Right':1,'Down':1}.get(key)
        if delta is not None:
            if self.filtered:self.choose((self.index+delta)%len(self.filtered))
            self.preview.canvases[0].focus_set()
            return 'break'
        return self.key(event)
    def rating_key(self,event):
        key=event.keysym.removeprefix('KP_')
        if key not in ('1','2','3','4','5') or not self.visible or not self.parent.winfo_ismapped():return
        if event.state & (0x4|0x8):return
        widget=event.widget
        if widget.winfo_toplevel()!=self.parent.winfo_toplevel():return
        if widget.winfo_class() in ('Entry','TEntry','Text','TCombobox','Spinbox','TSpinbox'):return
        # Only accept keyboard focus inside the gallery; lock overlay is outside it.
        while widget is not None and widget!=self.parent:widget=getattr(widget,'master',None)
        if widget!=self.parent:return
        if self.selected():self.score(int(key));return 'break'
    def key(self,event):
        if event.keysym=='Delete':return self.delete_key(event)
        result=self.rating_key(event)
        if result:return result
        delta={'Left':-1,'Right':1,'Up':-self.COLS,'Down':self.COLS}.get(event.keysym)
        if delta is not None:self.choose(self.index+delta);return 'break'
    def pin(self):
        item=self.selected()
        if not item:return
        p,m=item
        if p in self.pins:self.pins.pop(p)
        elif len(self.pins)<4:self.pins[p]=m
        else:messagebox.showinfo('比較','最大4枚です');return
        self.pin_label.configure(text=f'追加/解除 ({len(self.pins)}/4)')
    def clear_pins(self):
        self.pins.clear();self.pin_label.configure(text='比較に追加 (0/4)')
    def compare(self):
        if len(self.pins)<2:messagebox.showinfo('比較','2〜4枚を選択してください');return
        current=dict(self.items)
        compare_gui.compare(self.canvas.winfo_toplevel(),[(p,current.get(p,m)) for p,m in self.pins.items()],self.thumb)
    def check(self):
        compare_gui.check(self.canvas.winfo_toplevel(),list(self.filtered))
    def export(self):
        item=self.selected()
        if item:
            p,m=item;pixel_gui.open_dialog(self.canvas.winfo_toplevel(),p.parent/m['image'],self.root/'pixel_exports'/p.parent.name,m.get('asset_type','character'),options=self.preview.export_options())
