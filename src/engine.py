import argparse
import copy
import csv
import datetime
import html
import itertools
import json
import random
import time
import uuid
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import temp_cleanup
import private_png
import record_lock
from paths import ROOT
from run_diagnostics import Journal
from gpu_cooling import Cooling,CoolingError
FAVORITES_DIR = ROOT / 'favorites'
FAVORITES_DB = FAVORITES_DIR / 'favorites.json'


def load_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as out:json.dump(obj,out,ensure_ascii=False,indent=2)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def request(server, path, data=None, binary=False):
    req = Request(
        server.rstrip('/') + path,
        data=None if data is None else json.dumps(data).encode(),
        headers={'Content-Type': 'application/json'},
    )
    with urlopen(req, timeout=30) as r:
        return r.read() if binary else json.load(r)


def rel_to_root(path: Path):
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return str(path)


def maybe_rel(base: Path, target: Path):
    try:
        return target.resolve().relative_to(base.resolve()).as_posix()
    except Exception:
        return str(target)


def build_cards(folder: Path, rows):
    cards = []
    for r in rows:
        img_link = html.escape(r['image_link'])
        json_link = html.escape(r['json_link'])
        variant = html.escape(r.get('variant_label', ''))
        parent = html.escape(r.get('parent_label', ''))
        fav = '★ ' if r.get('favorite') else ''
        cards.append(
            '<article>'
            f'<a href="{img_link}"><img loading="lazy" src="{img_link}"></a>'
            f'<div>{fav}{html.escape(r["image"])} | Seed {r["seed"]} | CFG {r["cfg"]} | Steps {r["steps"]}</div>'
            f'<div><small>{variant}</small></div>'
            f'<div><small>{parent}</small></div>'
            f'<a href="{json_link}">生成条件 JSON</a>'
            '</article>'
        )
    html_text = (
        '<!doctype html><html lang="ja"><meta charset="utf-8"><title>Character Explorer</title>'
        '<style>'
        'body{background:#17191e;color:#eee;font:15px sans-serif;margin:24px}'
        'main{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}'
        'article{background:#252932;padding:12px;border-radius:10px}'
        'img{width:100%;height:360px;object-fit:contain;background:#eee}'
        'a{color:#9ad5ff}small{overflow-wrap:anywhere} code{background:#2d3440;padding:2px 4px;border-radius:4px}'
        '</style>'
        '<h1>Character Explorer</h1>'
        '<p>画像をクリックすると原寸表示。JSONで生成条件を確認。お気に入り登録はコマンドラインで <code>--favorite-json path/to/0007.json</code> を使用。</p>'
        '<main>' + ''.join(cards) + '</main></html>'
    )
    (folder / 'index.html').write_text(html_text, encoding='utf-8')


def build_gallery(folder: Path, metas):
    if folder.parent.name=='profiles':
        from profiles import all_completed
        metas=all_completed(folder)
    rows = []
    for meta in metas:
        if meta.get('status') != 'completed':
            continue
        json_path = folder / (Path(meta['image']).stem + '.json')
        if not json_path.is_file() or not (folder/meta['image']).is_file():continue
        rows.append({
            'image': meta['image'],
            'image_link': meta['image'],
            'json_link': json_path.name,
            'seed': meta['seed'],
            'cfg': meta['cfg'],
            'steps': meta['steps'],
            'variant_label': meta.get('variant_label', ''),
            'parent_label': meta.get('parent_label', ''),
            'favorite': meta.get('favorite', False),
        })
    build_cards(folder, rows)


def build_favorites_gallery(entries):
    FAVORITES_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for e in entries:
        p = ROOT / e['json']
        if not p.exists():
            continue
        meta = load_json(p)
        img = p.parent / meta['image']
        rows.append({
            'image': meta['image'],
            'image_link': maybe_rel(FAVORITES_DIR, img),
            'json_link': maybe_rel(FAVORITES_DIR, p),
            'seed': meta['seed'],
            'cfg': meta['cfg'],
            'steps': meta['steps'],
            'variant_label': meta.get('variant_label', ''),
            'parent_label': meta.get('parent_label', ''),
            'favorite': True,
        })
    build_cards(FAVORITES_DIR, rows)


def get_favorites():
    if FAVORITES_DB.exists():
        return load_json(FAVORITES_DB)
    return []


def set_favorites(entries):
    save_json(FAVORITES_DB, entries)
    build_favorites_gallery(entries)


def add_favorites(paths):
    entries = get_favorites()
    known = {e['json'] for e in entries}
    for path in paths:
        p = Path(path)
        if not p.is_absolute():
            p = ROOT / p
        p = p.resolve()
        with record_lock.hold(p.parent):
            meta = load_json(p)
            meta['favorite'] = True
            save_json(p, meta)
        rel = rel_to_root(p)
        if rel not in known:
            entries.append({'json': rel, 'added_at': datetime.datetime.now().isoformat(timespec='seconds')})
            known.add(rel)
    set_favorites(entries)


def list_variants(config):
    lib = config['variant_library']
    groups = config['variant_groups']
    print('Variant groups and selectable presets:\n')
    for group, names in groups.items():
        print(f'[{group}]')
        for name in names:
            desc = lib.get(name, {}).get('description', '')
            print(f'  - {name}: {desc}')
        print()


def keep_comfy_output(config):
    value=config.get('save_comfy_output',False)
    if type(value) is not bool:raise ValueError('save_comfy_output must be boolean')
    return value

def configure_output(workflow,config,prefix):
    """Set only the designated output node, preserving its image connection."""
    node=workflow['16']
    if node['class_type'] not in ('SaveImage','PreviewImage'):
        raise ValueError('Unsupported output node 16')
    if keep_comfy_output(config):
        node['class_type']='SaveImage'
        node['inputs']['filename_prefix']=prefix
    else:
        node['class_type']='PreviewImage'
        node['inputs'].pop('filename_prefix',None)
    if '_meta' in node:node['_meta']['title']=node['class_type']
    return workflow

def normalize_output(workflow):
    """Normalize output transport for content comparison only."""
    node=workflow['16']
    if node['class_type'] in ('SaveImage','PreviewImage'):
        node['class_type']='SaveImage'
        node['inputs'].pop('filename_prefix',None)
        if '_meta' in node:node['_meta']['title']='SaveImage'
    return workflow

def assert_nodes(base):
    expected = {
        '3': 'CLIPTextEncode',
        '4': 'CLIPTextEncode',
        '11': 'EmptyLatentImage',
        '14': 'KSampler',
        '16': 'SaveImage',
        '17': 'CheckpointLoaderSimple',
    }
    for k, t in expected.items():
        if k=='16' and base[k]['class_type'] in ('SaveImage','PreviewImage'):continue
        if base[k]['class_type'] != t:
            raise ValueError(f'Unexpected node {k}: {base[k]["class_type"]} != {t}')


def apply_text_edits(text, replace_map=None, append_text=None, strict=True):
    if replace_map:
        for old, new in replace_map.items():
            if old not in text:
                if strict:
                    raise ValueError(f'Missing replacement: {old}')
                continue
            text = text.replace(old, new)
    if append_text:
        append_text = append_text.strip(', ')
        if append_text:
            text = text.rstrip().rstrip(',') + ', ' + append_text
    return text


def apply_variant_to_workflow(workflow, variant, strict=True):
    variant_strict = variant.get('strict', strict)
    for node, key in [('3', 'positive'), ('4', 'negative')]:
        text = workflow[node]['inputs']['text']
        text = apply_text_edits(
            text,
            variant.get(f'{key}_replace'),
            variant.get(f'{key}_append'),
            strict=variant_strict,
        )
        workflow[node]['inputs']['text'] = text
    return workflow


def compose_workflow(base_workflow, group_selection, config, strict=True):
    workflow = copy.deepcopy(base_workflow)
    lib = config['variant_library']
    applied = []
    for group in config['group_order']:
        name = group_selection[group]
        variant = lib[name]
        workflow = apply_variant_to_workflow(workflow, variant, strict=strict)
        applied.append(name)
    return workflow, applied


def default_group_selection(config):
    selection = {}
    for group in config['group_order']:
        selection[group] = config['default_selection'].get(group, config['variant_groups'][group][0])
    return selection


def variant_label(selection):
    return ' | '.join(f'{g}:{n}' for g, n in selection.items())


def make_experiment_folder(kind='experiments'):
    run = datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:6]
    folder = ROOT / kind / run
    folder.mkdir(parents=True, exist_ok=True)
    return folder, run


def create_jobs_from_mode(config, base, args):
    rng = random.Random(config['search_seed'])
    mode = config['mode']
    count = args.count_override if args.count_override else int(config['count'])
    seeds = config.get('seeds', [])
    cfgs = config['cfg']
    stepss = config['steps']
    jobs = []

    def seed_for_index(i):
        if seeds:
            return seeds[i % len(seeds)]
        if i == 0:
            return base['14']['inputs']['seed']
        return rng.randrange(2**32)

    if mode == 'seed':
        selection = default_group_selection(config)
        for i in range(count):
            jobs.append({
                'seed': seed_for_index(i),
                'cfg': base['14']['inputs']['cfg'],
                'steps': base['14']['inputs']['steps'],
                'selection': selection.copy(),
                'source': 'seed',
            })
    elif mode == 'random':
        groups = config['variant_groups']
        for i in range(count):
            selection = {}
            for group in config['group_order']:
                selection[group] = rng.choice(groups[group])
            jobs.append({
                'seed': seed_for_index(i),
                'cfg': rng.choice(cfgs),
                'steps': rng.choice(stepss),
                'selection': selection,
                'source': 'random',
            })
    elif mode == 'grid':
        groups = config['variant_groups']
        group_lists = [groups[g] for g in config['grid_groups']]
        products = list(itertools.product(*(seeds or [base['14']['inputs']['seed']]), cfgs, stepss, *group_lists))
        if len(products) > count:
            raise ValueError(f'Grid has {len(products)} jobs, greater than count cap {count}. Reduce grid groups/options or raise count.')
        for combo in products:
            seed = combo[0]
            cfg = combo[1]
            step = combo[2]
            chosen = list(combo[3:])
            selection = default_group_selection(config)
            for group, name in zip(config['grid_groups'], chosen):
                selection[group] = name
            jobs.append({
                'seed': seed,
                'cfg': cfg,
                'steps': step,
                'selection': selection,
                'source': 'grid',
            })
    else:
        raise ValueError(f'Unknown mode: {mode}')
    return jobs


def load_parent_meta(path_str):
    p = Path(path_str)
    if not p.is_absolute():
        p = ROOT / p
    p = p.resolve()
    meta = load_json(p)
    return p, meta


def derive_jobs(config, args):
    parents = []
    if args.derive_parent:
        parents = list(args.derive_parent)
    elif args.derive_favorites:
        parents = [e['json'] for e in get_favorites()]
    else:
        return None, None, None

    if not parents:
        raise ValueError('No parents specified for derive mode.')

    rng = random.Random(config['search_seed'])
    derive_conf = config['derive']
    count_each = args.count_override if args.count_override else int(derive_conf['count'])
    all_jobs = []
    parent_records = []

    for parent in parents:
        parent_path, parent_meta = load_parent_meta(parent)
        parent_records.append((parent_path, parent_meta))

        parent_selection = parent_meta.get('group_selection')
        if parent_selection:
            base_api_path = parent_path.parent / 'base_api.json'
            base = load_json(base_api_path) if base_api_path.exists() else load_json(ROOT / config['workflow'])
            base_selection = parent_selection.copy()
            strict = True
        else:
            base = copy.deepcopy(parent_meta['api_workflow'])
            base_selection = None
            strict = False

        for _ in range(count_each):
            if base_selection is not None:
                selection = base_selection.copy()
                mutable_groups = list(derive_conf['mutable_groups'])
                mutate_n = min(int(derive_conf['mutations_per_child']), len(mutable_groups))
                chosen_groups = rng.sample(mutable_groups, k=mutate_n)
                for g in chosen_groups:
                    selection[g] = rng.choice(config['variant_groups'][g])
            else:
                selection = None
                chosen_groups = []

            job = {
                'seed': rng.randrange(2**32),
                'cfg': rng.choice(derive_conf['cfg']),
                'steps': rng.choice(derive_conf['steps']),
                'selection': selection,
                'source': 'derive',
                'parent_json': rel_to_root(parent_path),
                'parent_image': parent_meta['image'],
                'parent_seed': parent_meta.get('seed'),
                'parent_variant_label': parent_meta.get('variant_label', ''),
                'derive_mutated_groups': chosen_groups,
                'base_workflow': base,
                'strict': strict,
                'fallback_parent_workflow': copy.deepcopy(parent_meta.get('api_workflow', base)),
            }
            all_jobs.append(job)
    return all_jobs, parent_records, derive_conf


def plan_jobs(config, base, args):
    derived_jobs, parent_records, derive_conf = derive_jobs(config, args)
    if derived_jobs is not None:
        jobs = derived_jobs
        folder, run = make_experiment_folder('derived')
        mode_label = 'derive'
        run_meta = {
            'config': config,
            'parents': [rel_to_root(p) for p, _ in parent_records],
            'derive': derive_conf,
        }
    else:
        jobs = create_jobs_from_mode(config, base, args)
        folder, run = make_experiment_folder('experiments')
        mode_label = config['mode']
        run_meta = {'config': config}

    save_json(folder / 'experiment.json', run_meta)
    save_json(folder / 'base_api.json', base)

    plans = []
    for i, job in enumerate(jobs, 1):
        if job['selection'] is not None:
            if job['source'] == 'derive' and job.get('base_workflow') is not None and job.get('strict', False):
                workflow, applied = compose_workflow(job['base_workflow'], job['selection'], config, strict=True)
            elif job['source'] == 'derive' and job.get('strict') is False:
                workflow = copy.deepcopy(job['fallback_parent_workflow'])
                applied = []
            else:
                workflow, applied = compose_workflow(base, job['selection'], config, strict=True)
        else:
            workflow = copy.deepcopy(job['fallback_parent_workflow'])
            applied = []

        workflow['14']['inputs'].update(seed=job['seed'], cfg=job['cfg'], steps=job['steps'])
        workflow['11']['inputs']['batch_size'] = 1
        name = f'{i:04d}'
        configure_output(workflow,config,f'CharacterExplorer/{run}/{name}')
        meta = {
            'image': name + '.png',
            'status': 'planned',
            'seed': job['seed'],
            'cfg': job['cfg'],
            'steps': job['steps'],
            'mode': mode_label,
            'checkpoint': workflow['17']['inputs']['ckpt_name'],
            'width': workflow['11']['inputs']['width'],
            'height': workflow['11']['inputs']['height'],
            'positive_prompt': workflow['3']['inputs']['text'],
            'negative_prompt': workflow['4']['inputs']['text'],
            'api_workflow': workflow,
            'temp_cleanup': temp_cleanup.policy(config),
            'group_selection': job.get('selection'),
            'applied_variants': applied,
            'variant_label': variant_label(job['selection']) if job.get('selection') else '(parent prompt reused)',
            'favorite': False,
        }
        if job['source'] == 'derive':
            meta.update({
                'parent_json': job['parent_json'],
                'parent_image': job['parent_image'],
                'parent_seed': job['parent_seed'],
                'parent_variant_label': job['parent_variant_label'],
                'derive_mutated_groups': job['derive_mutated_groups'],
                'parent_label': f"from {job['parent_image']} | mutate: {', '.join(job['derive_mutated_groups']) or 'seed/cfg/steps only'}",
            })
        save_json(folder / (name + '.json'), meta)
        plans.append(meta)
    return folder, plans


@contextmanager
def run_lock(folder):
    path=folder/'.generation.lock'
    try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise RuntimeError('実験は実行中、または前回異常終了しました。実行中でないことを確認してから .generation.lock を削除してください。')
    try:
        with os.fdopen(fd,'w') as out:out.write(str(os.getpid()))
        yield
    finally:path.unlink(missing_ok=True)

def execute_plans(server, folder: Path, plans, timeout, stop_event=None, on_progress=None, prevent_idle_sleep=True, gpu_config=None, on_gpu=None, on_image_saved=None):
    from power import prevent_sleep
    with prevent_sleep(prevent_idle_sleep), run_lock(folder):
        return _execute_plans(server,folder,plans,timeout,stop_event,on_progress,gpu_config,on_gpu,on_image_saved)

def _execute_plans(server, folder: Path, plans, timeout, stop_event=None, on_progress=None,gpu_config=None,on_gpu=None,on_image_saved=None):
    """Cooperative stop: finish the submitted image, never interrupt another client's GPU job."""
    journal=Journal(folder)
    cooling=Cooling(gpu_config,journal,stop_event,on_gpu)
    journal.event('run_start',total=len(plans),timeout_seconds=timeout)
    try:
        return _execute_logged(server,folder,plans,timeout,stop_event,on_progress,journal,cooling,on_image_saved)
    except (Exception,KeyboardInterrupt) as exc:
        if not getattr(exc,'_diagnostic_logged',False):
            journal.failure(exc,'run_setup_or_finalize')
            journal.event('run_end',result='error')
        raise

def publish_png(target,data):
    fd,tmp=tempfile.mkstemp(prefix=target.name+'.',suffix='.tmp',dir=target.parent)
    try:
        with os.fdopen(fd,'wb') as out:out.write(private_png.pack(data))
        os.link(tmp,target)
    finally:os.unlink(tmp)

def _execute_logged(server,folder,plans,timeout,stop_event,on_progress,journal,cooling,on_image_saved=None):
    if not (stop_event is not None and stop_event.is_set()):
        try:request(server, '/system_stats')
        except (Exception,KeyboardInterrupt) as exc:
            journal.failure(exc,'connect');journal.event('run_end',result='connection_failed');exc._diagnostic_logged=True;raise
    completed = [m for m in plans if m.get('status')=='completed' and (folder/m['image']).is_file()]
    failed=False;generated=False;thermal_stop=False
    for meta in plans:
        if meta.get('status')=='completed':
            with record_lock.hold(folder):
                if (folder/meta['image']).is_file() or record_lock.deleted(folder,meta):continue
                raise ValueError('完成画像が欠落しています: '+meta['image'])
        if stop_event is not None and stop_event.is_set():break
        if not meta.get('prompt_id'):
            try:
                if not cooling.before_submit(rest=generated):break
            except CoolingError as exc:
                journal.failure(exc,'gpu_cooling');thermal_stop=True
                if on_gpu:on_gpu(str(exc))
                print('GPU safety stop:',exc,flush=True);break
        path = folder / (Path(meta['image']).stem + '.json')
        print('Generating', meta['image'], '|', meta['variant_label'], '| seed', meta['seed'], flush=True)
        phase='submit';started=time.monotonic();last_poll=started
        journal.event('image_start',image=meta['image'])
        try:
            pid=meta.get('prompt_id')
            if not pid:
                meta['status'] = 'submitting'
                save_json(path, meta)
                result = request(server, '/prompt', {'prompt': meta['api_workflow'], 'client_id': folder.name})
                pid = result['prompt_id']
            meta.update(status='queued', prompt_id=pid)
            save_json(path, meta)
            journal.event('queued',image=meta['image'],prompt_id=pid)
            phase='wait';deadline = time.monotonic() + timeout
            while True:
                cooling.sample('generating')
                now=time.monotonic()
                if now-last_poll>=30:
                    journal.event('waiting',image=meta['image'],prompt_id=pid,wait_seconds=round(now-started,1),poll_gap_seconds=round(now-last_poll,1));last_poll=now
                history = request(server, '/history/' + pid)
                if pid in history:
                    h = history[pid]
                    meta['server_status'] = h.get('status', {})
                    if h.get('status', {}).get('status_str') == 'error':
                        phase='server_error';raise RuntimeError(str(h['status']))
                    phase='output'
                    images = h.get('outputs', {}).get('16', {}).get('images', [])
                    if not images:
                        raise RuntimeError('No image output from node 16 (SaveImage/PreviewImage)')
                    image = images[0]
                    meta['server_image'] = image
                    phase='download'
                    journal.event('download',image=meta['image'],prompt_id=pid)
                    data = request(server, '/view?' + urlencode({k: image[k] for k in ('filename', 'subfolder', 'type')}), binary=True)
                    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
                        phase='output';raise RuntimeError('Expected PNG')
                    before_data=None
                    if meta.get('face_detailer',{}).get('enabled'):
                        before_images=h.get('outputs',{}).get(meta['face_detailer']['before_node'],{}).get('images',[])
                        if not before_images:raise RuntimeError('FaceDetailer before image missing')
                        before_data=request(server,'/view?'+urlencode({k:before_images[0][k] for k in ('filename','subfolder','type')}),binary=True)
                        if not before_data.startswith(private_png.PNG):raise RuntimeError('Expected before PNG')
                    phase='save';target=folder/meta['image']
                    with record_lock.hold(folder):
                        published=[]
                        try:
                            if before_data is not None:
                                before=target.with_name(target.stem+'.before.png')
                                publish_png(before,before_data);published.append(before)
                                meta['face_before']=before.name
                            publish_png(target,data);published.append(target)
                            meta['status']='completed'
                            meta.pop('error',None);meta.pop('cancel_reason',None);meta.pop('diagnostic_cause',None)
                            meta['generation_seconds']=round(time.monotonic()-started,3)
                            save_json(path,meta)
                        except Exception:
                            for q in published:q.unlink(missing_ok=True)
                            meta['status']='queued'
                            raise
                        completed.append(meta);generated=True
                        stamp=target.stat().st_mtime_ns
                        try:outcome=temp_cleanup.cleanup(server,meta,target,path,data)
                        except Exception as exc:outcome='error: '+str(exc)
                        meta['temp_cleanup_result']=outcome
                    # Completion is committed; callbacks may themselves access the record lock.
                    phase='finalize'
                    if on_image_saved is not None:
                        try:on_image_saved(path.resolve(),copy.deepcopy(meta),stamp)
                        except Exception as exc:print('Image notification failed:',repr(exc),flush=True)
                    if outcome!='disabled':
                        journal.event('temp_cleanup',image=meta['image'],result=outcome)
                    cooling.sample('saved',True)
                    journal.event('image_saved',image=meta['image'],seconds=meta['generation_seconds'],completed=len(completed),total=len(plans))
                    phase='finalize'
                    if on_progress is not None:on_progress(len(completed),len(plans))
                    with (folder / 'results.csv').open('w', encoding='utf-8-sig', newline='') as f:
                        wr = csv.DictWriter(f, fieldnames=['image', 'seed', 'cfg', 'steps', 'variant_label', 'parent_image'])
                        wr.writeheader()
                        report=completed
                        if folder.parent.name=='profiles':
                            from profiles import all_completed
                            report=all_completed(folder)
                        for m in report:
                            if not (folder/m['image']).is_file():continue
                            wr.writerow({
                                'image': m['image'], 'seed': m['seed'], 'cfg': m['cfg'], 'steps': m['steps'],
                                'variant_label': m.get('variant_label', ''), 'parent_image': m.get('parent_image', ''),
                            })
                    build_gallery(folder, plans)
                    break
                if time.monotonic() > deadline:
                    raise TimeoutError('Job may still be running on server; see prompt_id')
                time.sleep(1)
        except (Exception, KeyboardInterrupt) as e:
            failed=True
            cause=journal.failure(e,phase,image=meta['image'],prompt_id=meta.get('prompt_id'))
            # A failure in CSV/HTML after PNG and metadata publication must not invalidate the saved image.
            if meta.get('status')!='completed':
                meta.update(status='interrupted_or_failed',error=repr(e),diagnostic_cause=cause)
                save_json(path,meta)
            print('Stopped:', repr(e))
            break
    if stop_event is not None and stop_event.is_set():
        for meta in plans:
            if meta.get('status') in ('planned','cancelled'):
                meta['status']='cancelled'
                meta['cancel_reason']='user_stop'
                save_json(folder / (Path(meta['image']).stem + '.json'),meta)
    build_gallery(folder, plans)
    cooling.summary()
    journal.event('run_end',result='gpu_safety_stop' if thermal_stop else 'error' if failed else 'user_stop' if stop_event is not None and stop_event.is_set() else 'completed' if len(completed)==len(plans) else 'incomplete',completed=len(completed),total=len(plans))
    return completed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--list-variants', action='store_true')
    ap.add_argument('--count-override', type=int)
    ap.add_argument('--favorite-json', nargs='*')
    ap.add_argument('--derive-parent', nargs='*')
    ap.add_argument('--derive-favorites', action='store_true')
    args = ap.parse_args()

    config = load_json(ROOT / args.config)
    base = load_json(ROOT / config['workflow'])
    assert_nodes(base)

    if args.list_variants:
        list_variants(config)
        return
    if args.favorite_json is not None and len(args.favorite_json) > 0:
        add_favorites(args.favorite_json)
        print('Favorites updated:', FAVORITES_DB)
        return

    folder, plans = plan_jobs(config, base, args)
    print(f'{len(plans)} jobs | {folder}', flush=True)
    if args.dry_run:
        print('Dry run: no server requests')
        return
    completed = execute_plans(config['server'], folder, plans, config.get('timeout_seconds', 900), prevent_idle_sleep=config.get('prevent_idle_sleep',True),gpu_config=config.get('gpu_cooling'))
    print('Completed', len(completed), '/', len(plans))
    print(folder / 'index.html' if completed else folder)


if __name__ == '__main__':
    main()
