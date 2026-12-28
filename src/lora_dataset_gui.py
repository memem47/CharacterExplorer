import tkinter as tk
from tkinter import ttk,messagebox
from PIL import ImageTk
import lora_dataset as ds
import prompt_composer as pc
import private_png

def panel(parent,root,launch):
    d=ds.definition(root);name=tk.StringVar();style=tk.StringVar(value='厳選・標準（Y08）')
    count=tk.StringVar(value='5');seed=tk.StringVar();trigger=tk.StringVar(value='ce_character')
    top=ttk.Frame(parent);top.pack(fill='x')
    def names(axis):
        return [k for k in pc.presets(root)[axis] if axis!='character' or not k.endswith(' [顔アップ]')]
    for label,var,axis in [('キャラ',name,'character'),('画風',style,'style')]:
        ttk.Label(top,text=label).pack(side='left')
        b=ttk.Combobox(top,textvariable=var,state='readonly',values=names(axis),width=27);b.pack(side='left',fill='x',expand=True)
        b.configure(postcommand=lambda b=b,axis=axis:b.configure(values=names(axis)))
        if axis=='character' and names(axis):name.set(names(axis)[0])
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
    def generate():
        try:
            ids=[d['cases'][i]['id'] for i in cases.curselection()]
            s=ds.request(name.get(),style.get(),ids,int(count.get()),seed.get(),root)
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
        if active[0] in chosen:chosen[active[0]]=caption.get('1.0','end-1c').strip()
    def show(event=None):
        remember()
        sel=lst.curselection()
        if not sel:return
        p,m=rows[sel[0]];active[0]=str(p)
        try:
            with private_png.open_image(p.parent/m['image']) as im:
                im.thumbnail((420,420));photo[0]=ImageTk.PhotoImage(im.copy())
            image.configure(image=photo[0],text='')
            caption.delete('1.0','end');caption.insert('1.0',chosen.get(str(p),m['genes']['training_caption']))
        except Exception as e:image.configure(image='',text=str(e))
    lst.bind('<<ListboxSelect>>',show)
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
            remember()
            if active_name[0]!=name.get():
                if chosen and not messagebox.askyesno('切替','未出力の選択を解除しますか？',parent=parent):name.set(active_name[0]);return
                chosen.clear();active_name[0]=name.get()
            active[0]=None;rows[:]=ds.candidates(name.get(),root)
            valid={str(p) for p,m in rows}
            for k in list(chosen):
                if k not in valid:chosen.pop(k)
            redraw()
            if rows:lst.selection_clear(0,'end');lst.selection_set(0);show()
            else:image.configure(image='',text='候補画像なし');caption.delete('1.0','end')
        except Exception as e:messagebox.showerror('候補一覧',str(e),parent=parent)
    def toggle():
        if active[0] is None:return
        if active[0] in chosen:chosen.pop(active[0])
        else:chosen[active[0]]=caption.get('1.0','end-1c').strip()
        redraw()
    def export():
        try:
            remember()
            if not messagebox.askyesno('教師画像出力','通常PNG/TXTをlocalに出力します。独自PNG保護は適用されません。続けますか？',parent=parent):return
            out=ds.export(active_name[0],list(chosen.items()),trigger.get(),root)
            messagebox.showinfo('出力完了',str(out),parent=parent)
        except Exception as e:messagebox.showerror('出力',str(e),parent=parent)
    row=ttk.Frame(right);row.pack(fill='x')
    for label,fn in [('候補一覧更新',refresh),('採用／解除',toggle),('教師画像・TXT出力',export)]:
        ttk.Button(row,text=label,command=fn).pack(side='left')
    ttk.Label(parent,text='教師画像は目視で採用。キャプションは生成指示からの下書きです。実際の衣装・武器・表情を確認して修正してください。選択は現セッションのみ。',wraplength=900).pack(anchor='w')
