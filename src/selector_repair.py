"""Reconcile saved selectors with edited definitions, without writing any files."""
import copy
import bands
import pose_genes as pg
import anatomy
import assets
import details
import body_genes

def reconcile(config,lib):
    c=copy.deepcopy(config);changes=[]
    import clothing
    clothing.migrate(c,lib)
    import scene_genes
    changes.extend(scene_genes.repair_defaults(c,lib))
    def fix(parent,key,allowed,path,convert=None):
        old=parent[key]
        if not allowed:raise ValueError('候補定義が空です: '+path)
        if old['mode'] not in (('fixed','random','all') if path=='render_style' else ('fixed','random')):raise ValueError('不正な選択方式: '+path)
        if convert is not None:
            try:convert(old);return
            except ValueError:pass
        vals=[old['value']] if old['mode']=='fixed' else old.get('candidates',[])
        good=[v for v in vals if v in allowed]
        if len(good)==len(vals) and good:return
        # Do not silently substitute a different fixed selection; expose fallback in the GUI.
        new={'mode':'all' if old['mode']=='all' and len(good)>=2 else 'random','candidates':good or list(allowed)}
        parent[key]=new
        changes.append(path+': '+str(vals)+' → '+str(new['candidates']))
    for k in ('color','material','pose','face','hairstyle','haircolor','skincolor','eyecolor','outfit','age','head_ratio','injury'):
        fix(c,k,list(lib[k]),k)
    for k in scene_genes.DEFAULTS:
        if k in lib:fix(c,k,list(lib[k]),k)
    for k in body_genes.KEYS:
        if k in lib:
            c.setdefault(k,{'mode':'fixed','value':body_genes.DEFAULT})
            fix(c,k,list(lib[k]),k)
    if 'render_style' in lib:
        c.setdefault('render_style',{'mode':'fixed','value':'従来の画風'})
        fix(c,'render_style',list(lib['render_style']),'render_style')
    for k in ('exposure','mechanical','gender','gearquality'):
        minimum=bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0
        fix(c,k,list(bands.labels(lib[k])),k,lambda s,k=k,minimum=minimum:bands.chosen(s,lib[k],minimum))
    fix(c,'action_pose',['independent',*lib['action_pose']],'action_pose')
    if 'gui_whole_pose' in c:fix(c,'gui_whole_pose',list(lib['action_pose']),'gui_whole_pose')
    pc=pg.settings(c)
    for k in pg.AXES:
        if k in pg.NUM:
            b=pg.axis_bands(k,lib.get('independent_pose'))
            fix(pc['axes'],k,list(bands.labels(b)),'pose_control.'+k,lambda s,b=b:bands.chosen(s,b))
        else:fix(pc['axes'],k,list(pg.definition(lib.get('independent_pose'))['options'][k]),'pose_control.'+k)
    c['pose_control']=pc
    for k,allowed in anatomy.OPTIONS.items():fix(c['anatomy'],k,list(allowed),'anatomy.'+k)
    for k in anatomy.NUMBERS:
        b=lib['anatomy']['bands']
        fix(c['anatomy'],k,list(bands.labels(b)),'anatomy.'+k,lambda s:bands.chosen(s,b,endpoints=True))
    for kind in assets.TYPES[1:]:
        profile=c['asset_profiles'][kind]
        for key,allowed in [('shape',lib['assets']['shapes'][kind]),('color',lib['assets']['colors']),('material',lib['assets']['materials'])]:
            fix(profile,key,list(allowed),'asset_profiles.'+kind+'.'+key)
        b=lib['gearquality']
        fix(profile,'quality',list(bands.labels(b)),'asset_profiles.'+kind+'.quality',lambda s:bands.chosen(s,b))
    changes.extend(details.reconcile(c,lib))
    return c,changes
