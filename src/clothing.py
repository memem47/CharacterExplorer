"""Character clothing mode. Keep inactive selectors for switching back."""
MODES={'simple':'簡単設定','detailed':'詳細設定'}
def mode(config):
    if 'clothing_mode' in config:
        value=config['clothing_mode']
        if value not in MODES:raise ValueError('衣装設定モードが不正')
        return value
    s=config.get('outfit',{'mode':'fixed','value':'legacy'})
    values=[s.get('value')] if s.get('mode')=='fixed' else s.get('candidates',[])
    return 'detailed' if any(v not in (None,'legacy') for v in values) else 'simple'

def outfit_names(lib):
    return [n for n in lib['outfit'] if n!='legacy']

def migrate(config,lib):
    config['clothing_mode']=mode(config)
    names=outfit_names(lib)
    if not names:raise ValueError('衣装種類にlegacy以外の候補が必要です')
    s=config.get('outfit',{})
    values=[s.get('value')] if s.get('mode')=='fixed' else s.get('candidates',[])
    good=[v for v in values if v in names]
    if good!=values or not good:
        if not good:good=['civilian' if 'civilian' in names else names[0]]
        config['outfit']={'mode':'fixed','value':good[0]} if len(good)==1 else {'mode':'random','candidates':good}
    return config
