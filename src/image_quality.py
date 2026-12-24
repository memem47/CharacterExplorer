"""Shared quality tags; independent of sampling resolution/steps."""
def validate(rule):
    if not isinstance(rule,dict) or any(not isinstance(rule.get(k),list) or any(not isinstance(t,str) or not t.strip() for t in rule[k]) for k in ('positive','negative')):
        raise ValueError('image_quality.json: expected positive/negative tag lists')
    return rule

def apply(pos,neg,rule):
    if rule is None:return
    validate(rule)
    for target,key in ((pos,'positive'),(neg,'negative')):
        target.extend(t for t in rule[key] if t not in target)
