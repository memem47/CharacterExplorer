"""Optional composition constraint, independent of sampled pose and anatomy."""
POS=('full body','entire character visible','head-to-toe framing','wide shot','margin around the character')
NEG=('cropped','out of frame','close-up','upper body only','portrait crop','cut off head','cut off feet')
CONFLICT=('close-up','close up','upper body only','upper body shot','portrait crop','bust shot','waist-up','cowboy shot')
def apply(pos,neg,enabled):
    if not enabled:return pos,neg
    p=[x for x in pos.split(', ') if x not in CONFLICT]
    n=neg.split(', ')
    n=[x for x in n if x not in POS]
    return ', '.join(dict.fromkeys([*p,*POS])),', '.join(dict.fromkeys([*n,*NEG]))
