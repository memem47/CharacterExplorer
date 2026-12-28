"""Prepare and run an explicit local sd-scripts SDXL training job."""
import json, subprocess, re, os
from pathlib import Path
import lora_dataset as ds
import image_store
from paths import ROOT

def prepare(character,trigger,python,trainer,checkpoint,root=ROOT,*,steps=300,rank=16,resolution=768):
    python=Path(python).resolve();trainer=Path(trainer).resolve();checkpoint=Path(checkpoint).resolve()
    if not python.is_file() or not (trainer/'sdxl_train_network.py').is_file() or not checkpoint.is_file():
        raise ValueError('Python・sd-scripts・checkpointのパスを確認してください')
    if not 1<=steps<=10000 or rank not in (4,8,16,32,64) or resolution not in (512,768,1024):raise ValueError('学習設定が不正です')
    chosen=ds.load_selection(character,root)
    if not chosen:raise ValueError('教師画像を採用してください')
    dataset=ds.export(character,list(chosen.items()),trigger,root)
    meta=json.loads((dataset/'dataset.json').read_text(encoding='utf-8'))
    if checkpoint.name!=str(meta['checkpoint']).replace('\\','/').split('/')[-1]:
        raise ValueError('生成時と同名のcheckpointを指定してください: '+str(meta['checkpoint']))
    job=Path(root).resolve()/'lora_training'/image_store.run_id();job.mkdir(parents=True)
    config=job/'dataset.toml'
    config.write_text('[general]\ncaption_extension = ".txt"\nshuffle_caption = false\n[[datasets]]\nresolution = '+str(resolution)+'\nbatch_size = 1\nenable_bucket = true\nmin_bucket_reso = 256\nmax_bucket_reso = 1536\nbucket_reso_steps = 64\n[[datasets.subsets]]\nimage_dir = '+json.dumps(str(dataset.resolve()),ensure_ascii=False)+'\nnum_repeats = 1\n',encoding='utf-8')
    args=[str(python),'-u',str(trainer/'sdxl_train_network.py'),
          '--pretrained_model_name_or_path',str(checkpoint),'--dataset_config',str(config),
          '--output_dir',str(job),'--output_name','character','--save_model_as','safetensors',
          '--network_module','networks.lora','--network_dim',str(rank),'--network_alpha',str(rank//2),
          '--network_train_unet_only','--mixed_precision','fp16','--save_precision','fp16',
          '--gradient_checkpointing','--cache_latents','--cache_text_encoder_outputs','--sdpa',
          '--optimizer_type','AdamW','--learning_rate','0.0001','--max_train_steps',str(steps),
          '--lr_scheduler','constant','--max_data_loader_n_workers','0','--seed','42']
    spec=dict(command=args,cwd=str(trainer),dataset=str(dataset),checkpoint=str(checkpoint),steps=steps,rank=rank,resolution=resolution)
    (job/'job.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
    return job,spec

def start(job,spec):
    with (job/'training.log').open('wb') as log:
        return subprocess.Popen(spec['command'],cwd=spec['cwd'],stdout=log,stderr=subprocess.STDOUT,shell=False,env={**os.environ,'PYTHONUTF8':'1'})
