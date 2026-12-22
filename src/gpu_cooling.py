"""Local NVIDIA telemetry and cooperative cooling between image submissions."""
import csv
import math
import subprocess
import time

DEFAULTS={'enabled':False,'gpu_index':0,'high_c':75,'resume_c':65,'interval_seconds':5,'rest_seconds':5,'max_wait_seconds':1800}
class CoolingError(RuntimeError):pass

def settings(raw=None):
    if raw is not None and not isinstance(raw,dict):raise ValueError('GPU cooling settings must be an object')
    s={**DEFAULTS,**(raw or {})}
    if type(s['enabled']) is not bool:raise ValueError('GPU cooling enabled must be boolean')
    for k,lo,hi in [('gpu_index',0,63),('high_c',40,85),('resume_c',20,84),('interval_seconds',2,60),('rest_seconds',0,600),('max_wait_seconds',30,7200)]:
        if type(s[k]) is not int or not lo<=s[k]<=hi:raise ValueError('GPU cooling invalid '+k)
    if s['resume_c']>=s['high_c']:raise ValueError('再開温度は冷却開始温度未満にしてください')
    return s

def read_gpu(index):
    cmd=['nvidia-smi','-i',str(index),'--query-gpu=temperature.gpu,power.draw,utilization.gpu,memory.used','--format=csv,noheader,nounits']
    try:
        p=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=10,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        rows=list(csv.reader(p.stdout.strip().splitlines(),skipinitialspace=True))
        if len(rows)!=1 or len(rows[0])!=4:raise ValueError('unexpected nvidia-smi output')
        def number(v):
            try:
                n=float(v.strip())
                return n if math.isfinite(n) else None
            except ValueError:return None
        temp,power,util,memory=map(number,rows[0])
        if temp is None or not 0<=temp<=125:raise ValueError('GPU temperature unavailable')
        return dict(temperature_c=temp,power_w=power,utilization_pct=util,memory_mib=memory)
    except (OSError,subprocess.SubprocessError,ValueError) as e:
        raise CoolingError('GPU温度取得失敗: '+str(e)) from e

class Cooling:
    def __init__(self,config,journal,stop_event=None,notify=None):
        self.config=settings(config);self.journal=journal;self.stop=stop_event;self.notify=notify
        self.last_sample=None;self.last_time=-float('inf');self.failure=None;self.hot=False
        self.temperatures=[];self.cooling_seconds=0
    def stopped(self):return self.stop is not None and self.stop.is_set()
    def wait(self,seconds):
        if self.stop is not None:return self.stop.wait(seconds)
        time.sleep(seconds);return False
    def sample(self,phase,force=False):
        if not self.config['enabled']:return None
        if not force and time.monotonic()-self.last_time<self.config['interval_seconds']:return self.last_sample
        self.last_time=time.monotonic()
        try:d=read_gpu(self.config['gpu_index'])
        except CoolingError as e:
            self.failure=str(e);self.journal.event('gpu_monitor_error',phase=phase,message=self.failure)
            return None
        self.last_sample=d;temp=d['temperature_c'];self.temperatures.append(temp)
        if temp>=self.config['high_c']:self.hot=True
        self.journal.event('gpu_sample',phase=phase,gpu_index=self.config['gpu_index'],**d)
        if self.notify:self.notify(f'GPU {temp:g}℃ | {phase}')
        return d
    def before_submit(self,rest=False):
        if self.stopped():return False
        if not self.config['enabled']:return True
        if self.failure:raise CoolingError(self.failure)
        if rest and self.config['rest_seconds']:
            self.journal.event('gpu_rest',seconds=self.config['rest_seconds'])
            if self.wait(self.config['rest_seconds']):return False
        d=self.sample('before_submit',True)
        if self.failure:raise CoolingError(self.failure)
        if not self.hot:return not self.stopped()
        start=time.monotonic();self.journal.event('gpu_cooling_start',temperature_c=d['temperature_c'],resume_c=self.config['resume_c'])
        try:
            while d['temperature_c']>self.config['resume_c']:
                if self.notify:self.notify(f'GPU冷却待機 {d["temperature_c"]:g}℃ → {self.config["resume_c"]}℃')
                remaining=self.config['max_wait_seconds']-(time.monotonic()-start)
                if remaining<=0:raise CoolingError('GPU冷却待機の上限時間に到達')
                if self.wait(min(remaining,self.config['interval_seconds'])):return False
                d=self.sample('cooling',True)
                if self.failure:raise CoolingError(self.failure)
            self.hot=False
            return not self.stopped()
        finally:
            seconds=time.monotonic()-start;self.cooling_seconds+=seconds
            self.journal.event('gpu_cooling_end',seconds=round(seconds,2),temperature_c=self.last_sample['temperature_c'] if self.last_sample else None)
    def summary(self):
        if not self.config['enabled']:return
        t=self.temperatures
        self.journal.event('gpu_summary',samples=len(t),max_temperature_c=max(t) if t else None,mean_temperature_c=round(sum(t)/len(t),2) if t else None,cooling_seconds=round(self.cooling_seconds,2),monitor_error=self.failure)
