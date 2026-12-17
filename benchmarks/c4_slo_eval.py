"""C4 SLO evaluation (contention workload): 4 sessions (2 interactive, 2 batch)
compete for pool=2 backends. Compare SLO scheduling off vs on.
Protocol: research/MOSAIC2_SLO_PROTOCOL.md (addendum: contention variant required
because 8sess/8backend trace has no queueing)."""
import argparse, json, os, pathlib, subprocess, sys, threading, time, urllib.request, random, statistics

ROOT=pathlib.Path(__file__).resolve().parent.parent
MODEL=os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home()/"open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB=str(pathlib.Path.home()/"open-discovery/llama.cpp/build/bin/libllama.dylib")

PROMPT_I = "The quick brown fox jumps over the lazy dog. " * 10
PROMPT_B = "In a distant galaxy, scientists discovered a strange signal. " * 30

def post(base,path,obj,timeout=300):
    data=json.dumps(obj).encode(); req=urllib.request.Request(base+path,data=data,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.loads(r.read())
def getj(base,path,timeout=30):
    with urllib.request.urlopen(base+path,timeout=timeout) as r: return json.loads(r.read())
def wait_health(base,proc,log):
    for _ in range(180):
        try: return getj(base,'/health',timeout=5)
        except Exception:
            if proc.poll() is not None: raise RuntimeError('dead '+str(proc.returncode)+' '+open(log).read()[-1000:])
            time.sleep(1)
    raise RuntimeError('no health')

def run_arm(slo_scheduling, seed=42):
    port = 18230 if not slo_scheduling else 18231
    base=f'http://127.0.0.1:{port}'
    log=f'/tmp/c4_{slo_scheduling}.log'
    env=dict(os.environ); env['MOSAIC_LLAMA_LIB']=LIB
    cmd=[sys.executable,'python/mosaic_server.py','--model',MODEL,'--port',str(port),'--pool','2','--threads','1','--max-sessions','4','--total-ram-budget-mb','384']
    if slo_scheduling: cmd.append('--slo-scheduling')
    proc=subprocess.Popen(cmd,cwd=ROOT,stdout=open(log,'w'),stderr=subprocess.STDOUT,env=env)
    wait_health(base,proc,log)
    sessions=[
        {'sid':'I1','cls':'interactive','prompt':PROMPT_I,'max_tokens':16},
        {'sid':'I2','cls':'interactive','prompt':PROMPT_I,'max_tokens':16},
        {'sid':'B1','cls':'batch','prompt':PROMPT_B,'max_tokens':32},
        {'sid':'B2','cls':'batch','prompt':PROMPT_B,'max_tokens':32},
    ]
    # 5 rounds: each round all 4 sessions submit one request (contention 4->2)
    records=[]
    lock=threading.Lock()
    def one(sess, round_idx):
        t0=time.perf_counter()
        r=post(base,'/completion',{'prompt':sess['prompt'],'max_tokens':sess['max_tokens'],'arm':'adaptive','session_id':sess['sid'],'slo_class':sess['cls'],'budget_frac':1.0})
        lat=time.perf_counter()-t0
        rec={'session':sess['sid'],'cls':sess['cls'],'round':round_idx,'latency_s':lat,'n':len(r.get('tokens',[])),'err':r.get('error'),'demoted':r.get('demoted')}
        with lock: records.append(rec)
        return rec
    for rnd in range(5):
        threads=[threading.Thread(target=one,args=(s,rnd)) for s in sessions]
        for t in threads: t.start()
        for t in threads: t.join()
    post(base,'/shutdown',{}); proc.wait(timeout=60)
    return records

def summarize(records):
    out={}
    for cls in ['interactive','batch']:
        xs=[r['latency_s'] for r in records if r['cls']==cls and not r.get('err')]
        out[cls]={
            'n':len(xs),
            'p50': statistics.median(xs) if xs else None,
            'p95': sorted(xs)[max(0,int(0.95*(len(xs)-1)))] if xs else None,
            'p99': sorted(xs)[max(0,int(0.99*(len(xs)-1)))] if xs else None,
            'mean': statistics.mean(xs) if xs else None,
            'slo_violations_15s': sum(1 for x in xs if x>15.0),
            'slo_violations_45s': sum(1 for x in xs if x>45.0),
            'throughput_req_per_s': len(xs)/sum(xs) if sum(xs)>0 else None,
        }
    out['total']=len(records)
    out['errors']=sum(1 for r in records if r.get('err'))
    out['exact_n_all_present']=all(r.get('n') in (16,32) for r in records if not r.get('err')) # generation length proxy
    return out

def main():
    control=run_arm(False)
    treatment=run_arm(True)
    res={'kind':'MOSAIC2_C4_SLO_EVAL','control_records':control,'treatment_records':treatment,
         'control_summary':summarize(control),'treatment_summary':summarize(treatment),
         'note':'Contention variant: 4 sessions (2I/2B) on pool=2. SLO scheduling = interactive priority in admission queue.'}
    out=ROOT/'benchmarks/results/mosaic2_c4_slo_eval_20261217.json'
    out.write_text(json.dumps(res,indent=2))
    print(json.dumps({'control':res['control_summary'],'treatment':res['treatment_summary']},indent=2))
    print('saved',out)

if __name__=='__main__': main()
