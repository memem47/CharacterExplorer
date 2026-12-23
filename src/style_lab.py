"""Manual style-rule comparison; generation settings are shared by both panes."""
import copy
import style_explorer as se

def rule_from_text(fields):
    return se.validate_rule({k:se.unique(se.tags(fields.get(k,''))) for k in se.FIELDS})

def difference(edit,reference):
    return {k: {'edit_only':[t for t in edit.get(k,[]) if t not in reference.get(k,[])],
                'reference_only':[t for t in reference.get(k,[]) if t not in edit.get(k,[])]} for k in se.FIELDS}

class History:
    def __init__(self):
        self.entries=[];self.index=-1
    def add(self,entry):
        # Keep older files on disk even when a new branch replaces redo entries.
        self.entries=self.entries[:self.index+1]+[copy.deepcopy(entry)]
        self.index=len(self.entries)-1
        return self.current()
    def current(self):
        return copy.deepcopy(self.entries[self.index]) if self.index>=0 else None
    def move(self,delta):
        if self.entries:self.index=max(0,min(len(self.entries)-1,self.index+delta))
        return self.current()
