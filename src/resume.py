"""Resume immutable saved plans; never reroll genes or overwrite completed images."""
from pathlib import Path
import engine
import record_lock
from paths import ROOT

def inspect(folder,root=ROOT):
    folder=Path(folder).resolve();root=Path(root).resolve()
    folder.relative_to(root)
    with record_lock.hold(folder):return _inspect(folder,root)

def _inspect(folder,root):
    rel=folder.relative_to(root)
    if rel.parts==('images',) or (len(rel.parts)==2 and rel.parts[0]=='profiles'):return inspect_profile(folder)
    if len(rel.parts)!=2 or rel.parts[0] not in ('experiments','evolution','derived'):raise ValueError('実験フォルダを指定してください')
    manifest=engine.load_json(folder/'experiment.json')
    deleted=set(manifest.get('deleted_slots',[]))
    plans=[]
    for p in sorted(folder.glob('*.json'),key=lambda p:int(p.stem) if p.stem.isdecimal() else -1):
        if not p.stem.isdecimal():continue
        m=engine.load_json(p)
        if m.get('image')!=p.stem+'.png' or not isinstance(m.get('api_workflow'),dict):raise ValueError('不正な生成記録: '+p.name)
        plans.append(m)
    config=manifest['config'];args=manifest.get('args',{})
    expected=manifest.get('requested_count') or args.get('count') or config.get('count') or len(plans)
    expected_names=[f'{i:04d}' for i in range(1,expected+1)]
    retained=[name for name in expected_names if name not in deleted]
    if not plans or manifest.get('planning_complete') is False or len(plans)!=len(retained):raise ValueError('計画が未完成です。保存済み条件だけでは元の全計画を再現できません。')
    if [m['image'] for m in plans]!=[name+'.png' for name in retained]:raise ValueError('計画番号が欠落しています')
    done=sum(m.get('status')=='completed' and (folder/m['image']).is_file() for m in plans)
    return folder,manifest,plans,done

def inspect_profile(folder):
    # Multiple unfinished batches may coexist. Resume the newest eligible batch first.
    for p in sorted((folder/'runs').glob('*.json'),reverse=True):
        manifest=engine.load_json(p)
        if not manifest.get('planning_complete'):continue
        plans=[]
        deleted=set(manifest.get('deleted_slots',[]))
        retained=[stem for stem in manifest['slots'] if stem not in deleted]
        for stem in retained:
            q=folder/(stem+'.json')
            if not q.is_file():continue
            m=engine.load_json(q)
            if m.get('run_id')==p.stem:plans.append(m)
        if not any(m.get('status')!='completed' for m in plans):continue
        if len(plans)!=len(retained):raise ValueError('未完了計画のJSONが欠落しています')
        done=sum(m.get('status')=='completed' and (folder/m['image']).is_file() for m in plans)
        if any(m.get('status')=='completed' and not (folder/m['image']).is_file() for m in plans):raise ValueError('未完了計画内の完成画像が欠落しています')
        return folder,manifest,plans,done
    raise ValueError('未完了計画なし')

def list_runs(root=ROOT):
    result=[]
    for kind in ('experiments','evolution','derived'):
        for p in (Path(root)/kind).glob('*/experiment.json'):
            try:
                folder,manifest,plans,done=inspect(p.parent,root)
                if done<len(plans):result.append((folder,done,len(plans)))
            except (ValueError,OSError,KeyError,TypeError):continue
    shared=Path(root)/'images'
    if shared.is_dir():
        try:
            folder,manifest,plans,done=inspect(shared,root)
            if done<len(plans):result.append((folder,done,len(plans)))
        except (ValueError,OSError,KeyError,TypeError):pass
    for p in (Path(root)/'profiles').glob('*/profile.json'):
        try:
            folder,manifest,plans,done=inspect(p.parent,root)
            if done<len(plans):result.append((folder,done,len(plans)))
        except (ValueError,OSError,KeyError,TypeError):continue
    return sorted(result,key=lambda x:x[0].name,reverse=True)

def run(folder,stop_event=None,on_progress=None,root=ROOT,prevent_idle_sleep=True,gpu_config=None,on_gpu=None,on_image_saved=None):
    from power import prevent_sleep
    folder=Path(folder).resolve();folder.relative_to(Path(root).resolve())
    with prevent_sleep(prevent_idle_sleep), engine.run_lock(folder):
        from run_diagnostics import Journal
        journal=Journal(folder);journal.event('resume_start')
        try:result=_run(folder,stop_event,on_progress,root,gpu_config,on_gpu,on_image_saved)
        except (Exception,KeyboardInterrupt) as exc:
            journal.failure(exc,'resume_check');journal.event('resume_end',result='error');raise
        # Generation has its own session and terminal result; do not obscure it.
        return result

def _run(folder,stop_event,on_progress,root,gpu_config=None,on_gpu=None,on_image_saved=None):
    folder,manifest,plans,done=inspect(folder,root)
    config=manifest['config'];server=config['server'];timeout=config['timeout_seconds']
    # Resolve ambiguous submissions before issuing any new requests.
    for m in plans:
        if m.get('status')=='completed':
            with record_lock.hold(folder):
                if (folder/m['image']).is_file() or record_lock.deleted(folder,m):continue
                raise ValueError('完成画像が欠落しています: '+m['image'])
        if (folder/m['image']).exists():raise ValueError('未確定の画像ファイルが存在します。上書きしません: '+m['image'])
        pid=m.get('prompt_id')
        if pid:
            h=engine.request(server,'/history/'+pid).get(pid)
            if h is not None:
                if h.get('status',{}).get('status_str')=='error':
                    m.pop('prompt_id',None)
                # Successful history is retrieved by execute_plans, not resubmitted.
            else:
                q=engine.request(server,'/queue')
                active=[item[1] for key in ('queue_running','queue_pending') for item in q.get(key,[]) if len(item)>1]
                if pid not in active:raise ValueError('送信済み処理の結果が確認できません: '+m['image']+' / '+pid)
        elif m.get('status') in ('submitting','queued','interrupted_or_failed'):
            raise ValueError('送信結果が不明です。重複防止のため再送信しません: '+m['image'])
        m['status']='planned'
    if on_progress:on_progress(done,len(plans))
    engine._execute_plans(server,folder,plans,timeout,stop_event,on_progress,gpu_config if gpu_config is not None else config.get('gpu_cooling'),on_gpu,on_image_saved)
    return folder,plans
