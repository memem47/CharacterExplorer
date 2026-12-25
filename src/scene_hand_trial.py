"""Hand/weapon prompt rules shared by the paired trial and normal generation."""
LABELS={'AB':'現状基準','AC':'手の品質','AD':'剣の握り方','AE':'負タグ強化','AF':'握り方＋負タグ','AG':'人物別保持＋負タグ'}
import scene_policy

def extend(text,tags):
    seen={x.strip().casefold() for x in text.split(',')}
    return ', '.join([text]+[t for t in tags if t.casefold() not in seen]) if text else ', '.join(tags)

def variant(code,pos,neg,g,policy=None):
    policy=scene_policy.load() if policy is None else policy
    hand=policy['hand']
    if code not in LABELS:raise ValueError('Unknown hand trial')
    if code=='AC':pos=extend(pos,hand['quality'])
    if code in ('AD','AF','AG'):pos=extend(pos,hand['grip'])
    if code in ('AE','AF','AG'):neg=extend(neg,hand['negative'])
    if code=='AG':
        # Attach the grip to the actual sampled character, not hardcoded hair colors.
        for role in ('a','b'):
            marker=policy['role_prefix'][role]+g[role]
            if marker not in pos:raise ValueError('人物記述が見つかりません: '+role)
            pos=pos.replace(marker,marker+hand['role_suffix'],1)
    return pos,neg

def normal(pos,neg,g,policy=None):
    policy=scene_policy.load() if policy is None else policy
    """Adopt the AD grip rule only where evaluated: third-person waist-up duel."""
    rule=policy['hand']['normal']
    if rule.get('condition') and all((scene_policy.label_id(g.get(k)) if k in ('interaction','camera_distance') else g.get(k))==v for k,v in rule.items() if k!='condition'):
        return variant(rule['condition'],pos,neg,g,policy)
    return pos,neg
