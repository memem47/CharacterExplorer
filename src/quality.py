"""R10: fixed quality presets with composition-preserving second pass."""
import copy
import math
MODES=('low','standard','high','ultra')
LABELS={'low':'低品質（速度優先）','standard':'現状（標準）','high':'高品質（二段階）','ultra':'最高品質（二段階）'}
DEFAULT_REFINEMENT={'high':{'scale':1.5,'steps':20,'denoise':.25},'ultra':{'scale':2.,'steps':30,'denoise':.30}}

def selected(config,override=None):
    mode=config.get('quality','standard') if override is None else override
    if mode not in MODES:raise ValueError('quality must be low, standard, high or ultra')
    return mode

def dimensions(latent,scale):
    if type(scale) not in (int,float) or not .125<=scale<=4:raise ValueError('Invalid quality scale')
    result=tuple(max(64,round(latent[k]*scale/8)*8) for k in ('width','height'))
    if max(result)>8192:raise ValueError('Quality resolution exceeds 8192')
    return result

def refinement(config):
    mode=selected(config)
    if mode not in DEFAULT_REFINEMENT:return None
    # Separate keys deliberately avoid interpreting old single-pass scale/steps as refinement.
    p={**DEFAULT_REFINEMENT[mode],**config.get('refinement_presets',{}).get(mode,{})}
    if type(p['scale']) not in (int,float) or not 1<p['scale']<=4:raise ValueError('Refinement scale must be >1 and <=4')
    if type(p['steps']) is not int or not 1<=p['steps']<=10000:raise ValueError('Invalid refinement steps')
    if type(p['denoise']) not in (int,float) or not 0<p['denoise']<=.5:raise ValueError('Refinement denoise must be >0 and <=0.5')
    return p

def effective(config,workflow,override=None):
    """Prepare first pass and validate refinement. Do not alter original files."""
    c,w=copy.deepcopy(config),copy.deepcopy(workflow)
    mode=selected(c,override);c['quality']=mode
    if mode=='low':
        p=c.get('quality_presets',{}).get('low',{})
        steps=p.get('steps',16)
        if type(steps) is not int or not 1<=steps<=10000:raise ValueError('Invalid quality steps')
        width,height=dimensions(w['11']['inputs'],p.get('scale',640/832))
        w['11']['inputs'].update(width=width,height=height)
        c['steps']=[steps];w['14']['inputs']['steps']=steps
    elif mode in DEFAULT_REFINEMENT:
        p=refinement(c);dimensions(w['11']['inputs'],p['scale'])
        # The stock graph contract is required for a safe, predictable insertion.
        for key,cls in [('11','EmptyLatentImage'),('14','KSampler'),('15','VAEDecode'),('16','SaveImage')]:
            if w[key]['class_type']!=cls:raise ValueError('Unsupported refinement workflow node '+key)
        if w['15']['inputs'].get('samples')!=['14',0] or w['16']['inputs'].get('images')!=['15',0] or w['14']['inputs'].get('latent_image')!=['11',0]:
            raise ValueError('Refinement requires the standard latent/sampler/decode/save chain')
    return c,w

def finalize(config,workflow):
    """Append a second sampler after the first sampler, using the same conditioning."""
    w=copy.deepcopy(workflow)
    latent=w['11']['inputs'];width,height=latent['width'],latent['height']
    sampler=w['14']['inputs']
    info={'method':'single_pass','base_width':width,'base_height':height,'base_steps':sampler['steps'],'width':width,'height':height,'refinement':None}
    p=refinement(config)
    if p is None:return w,info
    width,height=dimensions(latent,p['scale'])
    # Numeric node IDs are allocated above any existing ID; never overwrite custom nodes.
    n=max([int(k) for k in w if k.isdecimal()]+[0])+1
    upscale,second=str(n),str(n+1)
    w[upscale]={'class_type':'LatentUpscale','inputs':{'samples':['14',0],'upscale_method':'bislerp','width':width,'height':height,'crop':'disabled'}}
    inputs=copy.deepcopy(sampler)
    inputs.update(latent_image=[upscale,0],steps=p['steps'],denoise=p['denoise'])
    w[second]={'class_type':'KSampler','inputs':inputs}
    w['15']['inputs']['samples']=[second,0]
    info.update(method='latent_two_pass',width=width,height=height,refinement={**p,'seed':inputs['seed'],'sampler_node':second,'upscale_node':upscale})
    return w,info
