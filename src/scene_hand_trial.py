"""Hand/weapon prompt rules shared by the paired trial and normal generation."""
LABELS={'AB':'現状基準','AC':'手の品質','AD':'剣の握り方','AE':'負タグ強化','AF':'握り方＋負タグ','AG':'人物別保持＋負タグ'}
HAND=('well-drawn hands','anatomically correct hands')
GRIP=('each holding a sword','firmly gripping the sword hilt','fingers wrapped around the hilt')
NEG=('bad hands','extra fingers','missing fingers','fused fingers','malformed hands','floating weapon','weapon fused with hand')

def extend(text,tags):
    seen={x.strip().casefold() for x in text.split(',')}
    return ', '.join([text]+[t for t in tags if t.casefold() not in seen]) if text else ', '.join(tags)

def variant(code,pos,neg,g):
    if code not in LABELS:raise ValueError('Unknown hand trial')
    if code=='AC':pos=extend(pos,HAND)
    if code in ('AD','AF','AG'):pos=extend(pos,GRIP)
    if code in ('AE','AF','AG'):neg=extend(neg,NEG)
    if code=='AG':
        # Attach the grip to the actual sampled character, not hardcoded hair colors.
        for role in ('a','b'):
            marker='character '+role.upper()+': '+g[role]
            if marker not in pos:raise ValueError('人物記述が見つかりません: '+role)
            pos=pos.replace(marker,marker+', firmly holding their own sword by its hilt',1)
    return pos,neg

def normal(pos,neg,g):
    """Adopt the AD grip rule only where evaluated: third-person waist-up duel."""
    if g.get('shot_mode')=='third' and g.get('interaction')=='剣戟' and g.get('camera_distance')=='腰上':
        return variant('AD',pos,neg,g)
    return pos,neg
