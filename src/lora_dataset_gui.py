import tkinter as tk
import threading,queue
import lora_ai_export
from tkinter import ttk,messagebox
from PIL import ImageTk
import lora_dataset as ds
import prompt_composer as pc
import private_png
import character_library as library

def panel(parent,root,launch,review=None):
    d=ds.definition(root);name=tk.StringVar();style=tk.StringVar(value='厳選・標準（Y08）')
    count=tk.StringVar(value='5');seed=tk.StringVar();trigger=tk.StringVar(value='ce_character')
    top=ttk.Frame(parent);top.pack(fill='x')
    def names(axis):
        return library.listing(root) if axis=='character' else list(pc.presets(root)[axis])
    for label,var,axis in [('キャラ',name,'character'),('画風',style,'style')]:
        ttk.Label(top,text=label).pack(side='left')
        b=ttk.Combobox(top,textvariable=var,state='readonly',values=names(axis),width=27);b.pack(side='left',fill='x',expand=True)
        b.configure(postcommand=lambda b=b,axis=axis:b.configure(values=names(axis)))
        if axis=='character' and names(axis):name.set(names(axis)[0])
    review_bar=ttk.Frame(parent);review_bar.pack(fill='x',pady=4)
    if review is not None:
        ttk.Button(review_bar,text='LoRA採用評価画面を開く',command=lambda:review(name.get()) if name.get() else messagebox.showinfo('LoRA','キャラを選択してください',parent=parent)).pack(side='left')
    export_state=tk.StringVar(value='')
    ttk.Label(review_bar,textvariable=export_state).pack(side='left',padx=4)
    def ai_export():
        character=name.get()
        if not character:
            messagebox.showinfo('AI評価','キャラを選択してください',parent=parent);return
        if not messagebox.askyesno('AI評価用ZIP','対象キャラの全教師候補を通常JPEGに変換し、外部共有可能なZIPをlocalに保存します。独自PNG保護は適用されません。続けますか？',parent=parent):return
        ai_button.configure(state='disabled');export_state.set('ZIP作成中')
        events=queue.Queue()
        def work():
            try:
                path=lora_ai_export.export(character,root,progress=lambda n,total:events.put(('progress',(n,total))))
                events.put(('done',path))
            except Exception as exc:events.put(('error',str(exc)))
        def poll():
            try:
                while True:
                    kind,value=events.get_nowait()
                    if kind=='progress':
                        export_state.set(f'ZIP {value[0]}/{value[1]}')
                    else:
                        ai_button.configure(state='normal')
                        export_state.set('ZIP出力完了' if kind=='done' else 'ZIP出力失敗')
                        if kind=='done':messagebox.showinfo('AI評価用ZIP',str(value)+'\n\n共有するのはこのZIPのみです。',parent=parent)
                        else:messagebox.showerror('AI評価用ZIP',value,parent=parent)
                        return
            except queue.Empty:parent.after(150,poll)
        threading.Thread(target=work,daemon=False).start();parent.after(150,poll)
    ai_button=ttk.Button(review_bar,text='AI評価用ZIP出力',command=ai_export);ai_button.pack(side='left')
    ttk.Button(parent,text='AI分類結果・ローカル分類・LoRA学習',command=lambda:__import__('lora_workbench_gui').open_window(parent,root,name.get(),trigger.get())).pack(anchor='w')
    body=ttk.Frame(parent);body.pack(fill='both',expand=True)
    left=ttk.Frame(body);left.pack(side='left',fill='y')
    right=ttk.Frame(body);right.pack(side='left',fill='both',expand=True)
    cases=tk.Listbox(left,selectmode='extended',exportselection=False,height=12,width=25)
    for c in d['cases']:cases.insert('end',c['label']+' 目標 '+str(c['target']))
    cases.selection_set(0,'end');cases.pack(fill='x')
    ttk.Button(left,text='全構図選択',command=lambda:cases.selection_set(0,'end')).pack(fill='x')
    ttk.Button(left,text='全解除',command=lambda:cases.selection_clear(0,'end')).pack(fill='x')
    for label,var in [('各構図の候補枚数',count),('探索Seed（空欄=乱数）',seed),('学習トリガー',trigger)]:
        ttk.Label(left,text=label).pack(anchor='w');ttk.Entry(left,textvariable=var).pack(fill='x')
    variation={}
    ttk.Label(left,text='変化させる要素（複数選択可）').pack(anchor='w')
    def choose(axis):
        win=tk.Toplevel(parent);win.title(pc.LABELS.get(axis,axis))
        options=list(pc.presets(root)[axis])
        if axis=='outfit':options=[x for x in options if x!='指定なし' and not x.endswith(' [顔アップ]')]
        box=tk.Listbox(win,selectmode='extended',exportselection=False,width=48,height=16)
        box.pack(fill='both',expand=True)
        for i,x in enumerate(options):
            box.insert('end',x)
            if x in variation.get(axis,[]):box.selection_set(i)
        def apply():
            variation[axis]=[options[i] for i in box.curselection()]
            labels[axis].set(str(len(variation[axis]))+'件')
            win.destroy()
        ttk.Button(win,text='適用（未選択=標準）',command=apply).pack()
    labels={}
    for axis in ('outfit','expression','style'):
        labels[axis]=tk.StringVar(value='標準')
        line=ttk.Frame(left);line.pack(fill='x')
        ttk.Button(line,text=pc.LABELS[axis],command=lambda a=axis:choose(a)).pack(side='left')
        ttk.Label(line,textvariable=labels[axis]).pack(side='left')
    bg=tk.StringVar(value=d['background'])
    ttk.Label(left,text='背景（; 区切りで複数）').pack(anchor='w')
    ttk.Entry(left,textvariable=bg).pack(fill='x')
    def generate():
        try:
            ids=[d['cases'][i]['id'] for i in cases.curselection()]
            s=ds.request(name.get(),style.get(),ids,int(count.get()),seed.get(),root,outfits=variation.get('outfit'),expressions=variation.get('expression'),styles=variation.get('style'),backgrounds=[x.strip() for x in bg.get().split(';') if x.strip()])
            if messagebox.askyesno('生成',str(s['count'])+'枚を生成しますか？',parent=parent):launch(s)
        except Exception as e:messagebox.showerror('生成',str(e),parent=parent)
    ttk.Button(left,text='選択構図の候補を一括生成',command=generate).pack(fill='x')
    rows=[];chosen={};active=[None];active_name=[None];photo=[None]
    summary=tk.StringVar()
    ttk.Label(right,textvariable=summary).pack(anchor='w')
    pane=ttk.Panedwindow(right,orient='horizontal');pane.pack(fill='both',expand=True)
    listing=ttk.Frame(pane);detail=ttk.Frame(pane);pane.add(listing,weight=1);pane.add(detail,weight=2)
    lst=tk.Listbox(listing,exportselection=False,width=32);lst.pack(side='left',fill='both',expand=True)
    scroll=ttk.Scrollbar(listing,command=lst.yview);scroll.pack(side='right',fill='y');lst.configure(yscrollcommand=scroll.set)
    image=ttk.Label(detail);image.pack(fill='both',expand=True)
    ttk.Label(detail,text='キャプション（実画像に合わせて修正）').pack(anchor='w')
    caption=tk.Text(detail,height=4,wrap='word');caption.pack(fill='x')
    def remember():
        if active[0] in chosen:
            chosen[active[0]]=caption.get('1.0','end-1c').strip()
            ds.save_selection(active_name[0],chosen,root)
    def show(event=None):
        remember()
        sel=lst.curselection()
        if not sel:return
        p,m=rows[sel[0]];active[0]=str(p)
        try:
            with private_png.open_image(p.parent/m['image']) as im:
                im.thumbnail((250,250));photo[0]=ImageTk.PhotoImage(im.copy())
            image.configure(image=photo[0],text='')
            caption.delete('1.0','end');caption.insert('1.0',chosen.get(str(p),m['genes']['training_caption']))
        except Exception as e:image.configure(image='',text=str(e))
    lst.bind('<<ListboxSelect>>',show)
    caption.bind('<FocusOut>',lambda e:remember())
    def redraw():
        idx=lst.curselection();lst.delete(0,'end')
        counts={}
        for p,m in rows:
            k=m['genes']['training_case']
            if str(p) in chosen:counts[k]=counts.get(k,0)+1
            lst.insert('end',('✓ ' if str(p) in chosen else '   ')+k+' ★'+str(m.get('rating') or '-')+' '+str(m.get('seed','')))
        if idx and idx[0]<len(rows):lst.selection_set(idx[0]);lst.see(idx[0])
        summary.set('採用 '+str(len(chosen))+' / 30枚  候補 '+str(len(rows))+'枚')
        selected=cases.curselection()
        cases.delete(0,'end')
        for c in d['cases']:cases.insert('end',c['label']+' '+str(counts.get(c['id'],0))+'/'+str(c['target']))
        for i in selected:cases.selection_set(i)
    def refresh():
        try:
            if review is None:remember()
            if active_name[0]!=name.get():
                chosen.clear();active_name[0]=name.get()
                chosen.update(ds.load_selection(active_name[0],root))
            if review is not None:
                chosen.clear();chosen.update(ds.load_selection(name.get(),root))
            active[0]=None;rows[:]=ds.candidates(name.get(),root)
            valid={str(p) for p,m in rows}
            for k in list(chosen):
                if k not in valid:chosen.pop(k)
            ds.save_selection(active_name[0],chosen,root)
            redraw()
            if rows:lst.selection_clear(0,'end');lst.selection_set(0);show()
            else:image.configure(image='',text='候補画像なし');caption.delete('1.0','end')
        except Exception as e:messagebox.showerror('候補一覧',str(e),parent=parent)
    def toggle():
        if active[0] is None:return
        if active[0] in chosen:chosen.pop(active[0])
        else:chosen[active[0]]=caption.get('1.0','end-1c').strip()
        ds.save_selection(active_name[0],chosen,root)
        redraw()
    def export():
        try:
            if review is not None:
                active_name[0]=name.get();chosen.clear();chosen.update(ds.load_selection(name.get(),root))
                valid={str(p) for p,m in ds.candidates(name.get(),root)}
                for key in list(chosen):
                    if key not in valid:chosen.pop(key)
            else:remember()
            if not messagebox.askyesno('教師画像出力','通常PNG/TXTをlocalに出力します。独自PNG保護は適用されません。続けますか？',parent=parent):return
            out=ds.export(active_name[0],list(chosen.items()),trigger.get(),root)
            messagebox.showinfo('出力完了',str(out),parent=parent)
        except Exception as e:messagebox.showerror('出力',str(e),parent=parent)
    row=ttk.Frame(review_bar);row.pack(side='right')
    for label,fn in [('候補一覧更新',refresh),('採用／解除',toggle),('教師画像・TXT出力',export)]:
        ttk.Button(row,text=label,command=fn).pack(side='left')
    if review is not None:
        right.pack_forget()
        for child in row.winfo_children():
            if child.cget('text') in ('候補一覧更新','採用／解除'):child.destroy()
        ttk.Label(body,text='候補の拡大・評価・採用・キャプション編集は上部の「LoRA採用評価画面を開く」から行います。',wraplength=650).pack(side='left',anchor='n',padx=12,pady=12)
    ttk.Label(parent,text='教師画像は目視で採用。キャプションは生成指示からの下書きです。実際の衣装・武器・表情を確認して修正してください。採用状態と編集済みキャプションはキャラ別にlocalへ保存。衣装・表情・画風は未選択なら標準設定。',wraplength=900).pack(anchor='w')
