"""Shareable review ZIP; original paths and checksums stay in a local map."""
import hashlib
import io
import json
import shutil
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw
import lora_dataset as ds
import image_store
import private_png
from paths import ROOT

GUIDE = """Review fictional character illustrations for visual consistency, not real-person identification.
Use individual images for detail; contact sheets are only an index.
Group by consistent face, hair, eyes and body proportions, independently of outfit, pose and background.
Mark uncertain or structurally broken images separately. Do not guess invisible features.
Return JSON with export_id, groups (id, representative_id, image_ids, notes),
and images (id, group_id or null, identity_score and quality_score on a 0–5 scale or null,
recommended boolean, reason, corrected_caption). Use every image ID exactly once in images.
Scores are subjective estimates, not calibrated probabilities. Recommend a diverse set of roughly
30 images from one consistent group, if available. Never invent IDs.
"""

def json_bytes(value):
    return json.dumps(value,ensure_ascii=False,indent=2).encode('utf-8')

def contact_sheet(entries):
    sheet=Image.new('RGB',(4*240,3*300),'white')
    draw=ImageDraw.Draw(sheet)
    for i,(key,im) in enumerate(entries):
        x=(i%4)*240;y=(i//4)*300
        thumb=im.copy();thumb.thumbnail((228,270),Image.Resampling.LANCZOS)
        sheet.paste(thumb,(x+(240-thumb.width)//2,y+4))
        draw.text((x+8,y+278),key,fill='black')
    out=io.BytesIO();sheet.save(out,format='JPEG',quality=90)
    return out.getvalue()

def export(character,root=ROOT,*,max_side=1024,progress=None):
    if not character.strip():raise ValueError('キャラクターを選択してください')
    if max_side not in (768,1024,1536):raise ValueError('画像サイズが不正です')
    root=Path(root).resolve()
    rows=sorted(ds.candidates(character,root),key=lambda item:str(item[0]))
    if not rows:raise ValueError('教師画像候補がありません')
    export_id=image_store.run_id()
    folder=root/'lora_ai_exports'/export_id
    folder.mkdir(parents=True,exist_ok=False)
    archive=folder/'ai_review.zip'
    manifest={'version':1,'export_id':export_id,'count':len(rows),'max_side':max_side,'images':[]}
    mapping={'version':1,'export_id':export_id,'character':character,'images':{}}
    sheet=[]
    try:
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for index,(path,meta) in enumerate(rows,1):
                path=path.resolve()
                source=(path.parent/meta['image']).resolve()
                if not path.is_relative_to(root) or source.parent!=path.parent:
                    raise ValueError('候補画像パスが不正です')
                raw=private_png.read(source)
                key=f'I{index:05d}'
                with Image.open(io.BytesIO(raw)) as im:
                    rgb=im.convert('RGB')
                    rgb.thumbnail((max_side,max_side),Image.Resampling.LANCZOS)
                # Fresh pixel buffer drops PNG metadata and embedded generation settings.
                clean=Image.new('RGB',rgb.size);clean.paste(rgb)
                buf=io.BytesIO();clean.save(buf,format='JPEG',quality=94,subsampling=0)
                filename='images/'+key+'.jpg'
                z.writestr(filename,buf.getvalue())
                manifest['images'].append(dict(id=key,file=filename,width=clean.width,height=clean.height,
                    training_case=meta['genes']['training_case']))
                mapping['images'][key]=dict(record=path.relative_to(root).as_posix(),
                    source=source.relative_to(root).as_posix(),sha256=hashlib.sha256(raw).hexdigest())
                sheet.append((key,clean))
                if len(sheet)==12 or index==len(rows):
                    z.writestr(f'contact_sheets/sheet_{(index-1)//12+1:03d}.jpg',contact_sheet(sheet))
                    sheet=[]
                if progress:progress(index,len(rows))
            z.writestr('manifest.json',json_bytes(manifest))
            z.writestr('REVIEW_INSTRUCTIONS.txt',GUIDE)
        (folder/'local_mapping.json').write_bytes(json_bytes(mapping))
    except BaseException:
        shutil.rmtree(folder,ignore_errors=True)
        raise
    return archive
