"""R03: deterministic, non-destructive pixel-grid conversion (Pillow optional)."""
import private_png
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import pixel_filters

def validate(width,height,colors,scale,dither):
    if any(type(x) is not int for x in (width,height,colors,scale)):raise ValueError('整数を指定してください')
    if not 8<=width<=512 or not 8<=height<=512:raise ValueError('ドット解像度は8～512')
    if not 2<=colors<=256:raise ValueError('色数は2～256')
    if not 1<=scale<=8:raise ValueError('拡大倍率は1～8')
    if dither not in ('none','floyd'):raise ValueError('Invalid dither')

def convert(source,width=64,height=96,colors=32,scale=4,dither='none',method='standard',strength=50):
    validate(width,height,colors,scale,dither)
    pixel_filters.validate(method,strength)
    try:from PIL import Image
    except ImportError as e:raise RuntimeError('Pillowが必要です: python -m pip install Pillow') from e
    with private_png.open_image(source) as original:
        rgba=original.convert('RGBA')
        source_size=rgba.size
    # Fit within the grid without distortion or cropping, on transparent padding.
    factor=min(width/rgba.width,height/rgba.height)
    size=(max(1,min(width,round(rgba.width*factor))),max(1,min(height,round(rgba.height*factor))))
    rgba=pixel_filters.resize(rgba,size,method,strength)
    alpha=rgba.getchannel('A').point(lambda x:255 if x>=128 else 0)
    # Learn colors only from visible pixels; transparent RGB must not consume palette slots.
    rgb=rgba.convert('RGB')
    visible=[p for p,a in zip(rgb.getdata(),alpha.getdata()) if a]
    if not visible:raise ValueError('有効な不透明画素がありません')
    sample=Image.new('RGB',(len(visible),1));sample.putdata(visible)
    palette=sample.quantize(colors=colors,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    # Pillow may pad palette with black entries; restrict the mapping to actual learned colors.
    raw=palette.getpalette();used=sorted(set(palette.getdata()))
    learned=[tuple(raw[i*3:i*3+3]) for i in used]
    if dither=='floyd':
        pal=Image.new('P',(1,1));pal.putpalette([c for p in (learned+[learned[-1]]*(256-len(learned))) for c in p])
        reduced=rgb.quantize(palette=pal,dither=Image.Dither.FLOYDSTEINBERG).convert('RGB')
    else:
        reduced=Image.new('RGB',size);cache={}
        def closest(p):
            if p not in cache:cache[p]=min(learned,key=lambda q:sum((x-y)**2 for x,y in zip(p,q)))
            return cache[p]
        reduced.putdata([closest(p) for p in rgb.getdata()])
    reduced=reduced.convert('RGBA');reduced.putalpha(alpha)
    grid=Image.new('RGBA',(width,height),(0,0,0,0))
    grid.paste(reduced,((width-size[0])//2,(height-size[1])//2))
    actual=len({p[:3] for p in grid.getdata() if p[3]})
    if actual>colors:raise RuntimeError('Palette limit exceeded')
    preview=grid.resize((width*scale,height*scale),Image.Resampling.NEAREST)
    info=dict(source_size=list(source_size),grid_size=[width,height],content_size=list(size),palette_limit=colors,actual_colors=actual,preview_scale=scale,dither=dither,alpha_threshold=128,method=method,strength=strength)
    return grid,preview,info

def export(source,destination,width=64,height=96,colors=32,scale=4,dither='none',method='standard',strength=50):
    source=Path(source).resolve();destination=Path(destination).resolve()
    grid,preview,info=convert(source,width,height,colors,scale,dither,method,strength)
    info.update(source=str(source),source_sha256=hashlib.sha256(private_png.read(source) if source.suffix.lower()=='.png' else source.read_bytes()).hexdigest())
    destination.mkdir(parents=True,exist_ok=True)
    stem=f'{source.stem}_{width}x{height}_{colors}c_{dither}_x{scale}'
    if method!='standard':stem+=f'_{method}_{strength}'
    # Reserve a fresh directory atomically so existing exports are never overwritten.
    index=1
    while True:
        folder=destination/(stem if index==1 else f'{stem}_{index}')
        try:folder.mkdir();break
        except FileExistsError:index+=1
    try:
        grid.save(folder/'sprite.png');preview.save(folder/'preview.png')
        (folder/'export.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    except Exception:
        import shutil
        shutil.rmtree(folder)
        raise
    return folder,info

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--width',type=int,default=64);p.add_argument('--height',type=int,default=96)
    p.add_argument('--colors',type=int,default=32);p.add_argument('--scale',type=int,default=4)
    p.add_argument('--dither',choices=('none','floyd'),default='none')
    p.add_argument('--method',choices=tuple(pixel_filters.METHODS),default='standard');p.add_argument('--strength',type=int,default=50)
    a=p.parse_args();folder,info=export(a.source,a.output,a.width,a.height,a.colors,a.scale,a.dither,a.method,a.strength)
    print(folder);print(json.dumps(info,ensure_ascii=False))
if __name__=='__main__':main()
