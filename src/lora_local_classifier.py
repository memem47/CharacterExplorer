"""Offline DINOv2 similarity experiment for fictional illustrations."""
import json
from pathlib import Path
from PIL import Image
import lora_ai_export as ae
import private_png
from paths import ROOT

def cluster(similarity,threshold):
    # Complete linkage avoids chaining together mutually dissimilar pictures.
    groups=[[i] for i in range(len(similarity))]
    while len(groups)>1:
        best=None
        for i in range(len(groups)):
            for j in range(i+1,len(groups)):
                score=min(float(similarity[a][b]) for a in groups[i] for b in groups[j])
                if score>=threshold and (best is None or score>best[0]):best=(score,i,j)
        if best is None:break
        _,i,j=best;groups[i]+=groups.pop(j)
    return sorted(groups,key=lambda g:(-len(g),g[0]))

def classify(character,model_folder,root=ROOT,threshold=.80,progress=None):
    if not .0<threshold<=1:raise ValueError('閾値は0より大きく1以下')
    import torch
    from transformers import AutoImageProcessor,AutoModel
    model_folder=Path(model_folder).resolve()
    if not model_folder.is_dir():raise ValueError('DINOv2のローカルモデルフォルダを指定')
    processor=AutoImageProcessor.from_pretrained(str(model_folder),local_files_only=True,trust_remote_code=False)
    model=AutoModel.from_pretrained(str(model_folder),local_files_only=True,trust_remote_code=False).eval().cpu()
    archive=ae.export(character,root)
    mapping=json.loads((archive.parent/'local_mapping.json').read_text(encoding='utf-8'))
    ids=list(mapping['images']);vectors=[]
    for i,key in enumerate(ids,1):
        with private_png.open_image(Path(root)/mapping['images'][key]['source']) as im:
            rgb=im.convert('RGB')
        # Whole image only: clothes/pose/background can influence similarity.
        rgb.thumbnail((518,518))
        canvas=Image.new('RGB',(518,518),'white')
        canvas.paste(rgb,((518-rgb.width)//2,(518-rgb.height)//2))
        with torch.inference_mode():
            output=model(**processor(images=canvas,return_tensors='pt'))
            v=torch.nn.functional.normalize(output.last_hidden_state[:,0,:].float(),dim=-1)
        vectors.append(v[0])
        if progress:progress(i,len(ids))
    matrix=torch.stack(vectors);sim=(matrix@matrix.T).tolist()
    clusters=cluster(sim,threshold);groups=[];rows=[]
    for n,members in enumerate(clusters,1):
        gid=f'G{n:03d}'
        representative=max(members,key=lambda i:sum(sim[i][j] for j in members))
        groups.append(dict(id=gid,representative_id=ids[representative],image_ids=[ids[i] for i in members],notes='DINOv2全画像類似度による仮分類'))
        for i in members:
            rows.append(dict(id=ids[i],group_id=gid,identity_score=None,quality_score=None,recommended=False,reason=f'代表とのcosine={sim[i][representative]:.3f}（本人同一性ではない）',corrected_caption=''))
    result=dict(export_id=mapping['export_id'],groups=groups,images=rows,method='dinov2_whole_image_cpu',threshold=threshold)
    path=archive.parent/'local_classification.json';path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return path
