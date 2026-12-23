"""Pure filtering and pagination for completed-image metadata."""
def filter_items(items,rating='all',kind='all',style='all',query='',order='newest'):
    result=[]
    query=query.casefold().strip()
    for path,m in items:
        score=m.get('rating')
        if rating=='discard' and not m.get('discard_candidate'):continue
        if rating=='unrated' and score in (1,2,3,4,5):continue
        if rating in ('1','2','3','4','5') and score!=int(rating):continue
        if rating=='4+' and score not in (4,5):continue
        if kind!='all' and m.get('asset_type','character')!=kind:continue
        if style!='all' and m.get('art_style','normal')!=style:continue
        if query and query not in (str(path)+' '+str(m.get('variant_label',''))).casefold():continue
        result.append((path,m))
    if order=='rating':result.sort(key=lambda x:(x[1].get('rating') or 0,str(x[0])),reverse=True)
    elif order=='oldest':result.sort(key=lambda x:str(x[0]))
    else:result.sort(key=lambda x:str(x[0]),reverse=True)
    return result

def page_slice(items,page,size=24):
    if size<1:raise ValueError('Invalid page size')
    pages=max(1,(len(items)+size-1)//size)
    page=max(0,min(page,pages-1))
    return items[page*size:(page+1)*size],page,pages
