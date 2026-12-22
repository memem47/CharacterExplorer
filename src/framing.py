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

PORTRAIT_POS=('head and shoulders portrait','bust shot','face clearly visible','centered face','head fully inside frame','clothed upper body')
PORTRAIT_NEG=('full body','long shot','wide shot','head-to-toe framing','cut off head')
PORTRAIT_CONFLICT=(*POS,'full character illustration','full body character','full-body character','full body shot','standing full body','entire body','whole body','full-length portrait','full length','standing pose','feet visible','both feet visible','legs visible')
def portrait(pos,neg):
    p=[x for x in pos.split(', ') if x not in PORTRAIT_CONFLICT and x not in PORTRAIT_NEG]
    n=[x for x in neg.split(', ') if x not in (*PORTRAIT_POS,'close-up','close up','upper body only','upper body shot','portrait crop','waist-up','cropped','cut off feet')]
    return ', '.join(dict.fromkeys([*p,*PORTRAIT_POS])),', '.join(dict.fromkeys([*n,*PORTRAIT_NEG]))
