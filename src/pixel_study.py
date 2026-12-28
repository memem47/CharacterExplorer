"""Local sprite experiment exports; never alter original images or ratings."""
from pathlib import Path
from PIL import Image,ImageDraw
import engine,image_store,private_png,record_lock
from paths import ROOT

def cutout(im):
    # Flood only edge-connected near-white pixels; keep enclosed white clothing.
    im=im.convert('RGBA')
    rgb=im.convert('RGB')
    mask=Image.new('L',im.size)
    mask.putdata([255 if min(p)>=235 and max(p)-min(p)<=20 else 0 for p in rgb.getdata()])
    w,h=im.size
    for x in range(w):
        for y in (0,h-1):
            if mask.getpixel((x,y))==255:ImageDraw.floodfill(mask,(x,y),128)
    for y in range(h):
        for x in (0,w-1):
            if mask.getpixel((x,y))==255:ImageDraw.floodfill(mask,(x,y),128)
    alpha=Image.new('L',im.size)
    alpha.putdata([0 if p==128 else 255 for p in mask.getdata()])
    im.putalpha(alpha)
    box=alpha.getbbox()
    if not box:raise ValueError('Empty foreground')
    return im.crop(box)

def sprites(images,size,colors):
    # One scale and one palette for all poses, not independent per-frame palettes.
    scale=(size-6)/max(max(im.size) for im in images)
    frames=[]
    for im in images:
        w,h=(max(1,round(v*scale)) for v in im.size)
        im=im.resize((w,h),Image.Resampling.LANCZOS)
        alpha=im.getchannel('A').point(lambda v:255 if v>=128 else 0)
        im.putalpha(alpha)
        frame=Image.new('RGBA',(size,size))
        frame.paste(im,((size-w)//2,size-3-h))
        frames.append(frame)
    pixels=[p[:3] for im in frames for p in im.getdata() if p[3]>=128]
    if not pixels:raise ValueError('No visible sprite pixels')
    sample=Image.new('RGB',(len(pixels),1));sample.putdata(pixels)
    palette=sample.quantize(colors=colors,method=Image.Quantize.MEDIANCUT)
    out=[]
    for im in frames:
        q=im.convert('RGB').quantize(palette=palette,dither=Image.Dither.NONE).convert('RGBA')
        q.putalpha(im.getchannel('A'));out.append(q)
    return out

def export(run,root=ROOT):
    root=Path(root);folder=image_store.directory(root)
    if Path(run).name!=run:raise ValueError('Invalid run')
    manifest=engine.load_json(folder/'runs'/(run+'.json'))
    comp=manifest['comparison']
    if comp['experiment']!=20:raise ValueError('Not a pixel experiment')
    output=root/'reports'/'scene_comparison'/run/'pixel'
    output.mkdir(parents=True,exist_ok=True)
    # Clear only our derived files so incomplete reruns cannot leave stale previews.
    for name in ('64_16','64_32','96_16','96_32'):
        for suffix in ('_sheet.png','_preview.gif'):
            (output/(name+suffix)).unlink(missing_ok=True)
    chosen=[];missing=[]
    with record_lock.hold(folder):
        for case in comp['subjects']:
            candidates=[]
            for row in comp['rows']:
                if row['study_subject']!=case['id']:continue
                p=folder/(Path(row['image']).stem+'.json')
                if not p.exists():continue
                m=engine.load_json(p)
                if m.get('status')!='completed' or m.get('discard_candidate') or not (folder/row['image']).exists():continue
                candidates.append((m.get('rating') or 0,row))
            candidates.sort(key=lambda a:(-a[0],a[1]['comparison_group']))
            if not candidates:missing.append(case['id']);continue
            rating,row=candidates[0]
            with private_png.open_image(folder/row['image']) as im:cut=cutout(im)
            chosen.append((case['id'],row['image'],rating,cut))
    result={'run':run,'selected':[dict(pose=k,image=p,rating=v) for k,p,v,_ in chosen],'missing':missing,'note':'Highest rated non-discarded candidate; ties use earliest seed group. Unrated candidates are provisional. Background removal is edge-connected near-white threshold, not segmentation.'}
    if not missing:
        for size in (64,96):
            for colors in (16,32):
                key=f'{size}_{colors}'
                frames=sprites([v[3] for v in chosen],size,colors)
                sheet=Image.new('RGBA',(size*len(frames),size))
                for i,frame in enumerate(frames):sheet.paste(frame,(i*size,0))
                sheet.save(output/(key+'_sheet.png'))
                # Playback is a pose sequence, not interpolated motion.
                order=[0,1,0,2,0,3,0,4]
                preview=[frames[i].resize((size*4,size*4),Image.Resampling.NEAREST) for i in order]
                preview[0].save(output/(key+'_preview.gif'),save_all=True,append_images=preview[1:],duration=[500,180,350,300,350,200,350,700],loop=0,disposal=2)
    engine.save_json(output/'selection.json',result)
    return output
