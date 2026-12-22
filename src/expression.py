"""Fixed art-direction mode, independent of inherited genes."""
MODES = {'standard':'標準（非性的）','fashion':'成人向けファッション','combat':'戦闘アクション'}
def selected(c, override=None):
    mode = c.get('expression','standard') if override is None else override
    if mode not in MODES: raise ValueError('Invalid expression mode')
    return mode

def apply(mode,pos,neg):
    if mode not in MODES: raise ValueError('Invalid expression mode')
    pos.extend(['adult character','opaque clothing','nonsexual character design'])
    neg.extend(['nude','naked','explicit','pornographic','sexually suggestive pose','transparent clothing','child','minor','childlike appearance'])
    if mode == 'combat':
        pos.extend(['dynamic game combat illustration','non-graphic action scene'])
        neg.extend(['gore','graphic injury','dismemberment'])
    if mode == 'fashion':
        pos.extend(['adult fashion editorial styling','elegant tailoring','confident natural posture'])
