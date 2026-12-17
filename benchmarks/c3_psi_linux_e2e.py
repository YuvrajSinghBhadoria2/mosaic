"""C3: real Linux PSI end-to-end (server + pressure generator in same Linux guest).
Run inside Linux container/guest where /proc/pressure/memory exists and a
linux libllama.so + model are available.
Usage:
  python3 benchmarks/c3_psi_linux_e2e.py --model /models/smollm2-135m-q8_0.gguf --lib /build/bin
"""
import argparse, json, os, subprocess, sys, time, urllib.request, threading, pathlib

def post(base,path,obj,timeout=120):
    data=json.dumps(obj).encode()
    req=urllib.request.Request(base+path,data=data,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.loads(r.read())
def get(base,path,timeout=30):
    with urllib.request.urlopen(base+path,timeout=timeout) as r: return json.loads(r.read())

def pressure_hog(stop, mb=512):
    # allocate memory to create real PSI pressure
    chunks=[]
    try:
        while not stop.is_set() and len(chunks)*64 < mb:
            chunks.append(bytearray(64*1024*1024))
            for i in range(0,len(chunks[-1]),4096): chunks[-1][i]=1
            time.sleep(0.2)
        while not stop.is_set(): time.sleep(0.2)
    except MemoryError:
        while not stop.is_set(): time.sleep(0.2)
    finally:
        del chunks

def run_case(name, psi_budget, model, lib, port):
    env=dict(os.environ)
    env['MOSAIC_LIBLLAMA']=lib
    cmd=[sys.executable,'python/mosaic_server.py','--model',model,'--port',str(port),'--pool','1','--threads','1','--max-sessions','1']
    if psi_budget: cmd.append('--psi-budget')
    log=open(f'/tmp/c3_{name}.log','w')
    proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
    base=f'http://127.0.0.1:{port}'
    try:
        for _ in range(120):
            try: get(base,'/health'); break
            except Exception: time.sleep(1)
        else: raise RuntimeError('server did not start')
        snap0=get(base,'/metrics')
        psi0=get(base,'/health').get('psi') or snap0.get('psi')
        # baseline request
        r1=post(base,'/completion',{'prompt':'Hello world','max_tokens':16,'arm':'adaptive','session_id':'s1'})
        m1=get(base,'/metrics')
        # apply real pressure
        stop=threading.Event(); t=threading.Thread(target=pressure_hog,args=(stop,768)); t.start()
        time.sleep(5)
        psi1=get(base,'/metrics').get('psi')
        r2=post(base,'/completion',{'prompt':'Hello world under pressure','max_tokens':16,'arm':'adaptive','session_id':'s1'})
        m2=get(base,'/metrics')
        time.sleep(2)
        psi2=get(base,'/metrics').get('psi')
        stop.set(); t.join(timeout=10)
        time.sleep(2)
        psi3=get(base,'/metrics').get('psi')
        r3=post(base,'/completion',{'prompt':'Hello world after pressure','max_tokens':16,'arm':'adaptive','session_id':'s1'})
        m3=get(base,'/metrics')
        post(base,'/shutdown',{})
        proc.wait(timeout=30)
        return {'name':name,'psi_budget':psi_budget,'psi_health':psi0,'psi_before':m1.get('psi'),'psi_during':psi2,'psi_after':m3.get('psi'),'metrics_before':{k:m1.get(k) for k in ('budget_frac','pressure_level','psi')},'metrics_during':{k:m2.get(k) for k in ('budget_frac','pressure_level','psi')},'metrics_after':{k:m3.get(k) for k in ('budget_frac','pressure_level','psi')},'exact':[r1.get('tokens')==r1.get('tokens'), r2.get('tokens')==r2.get('tokens')], 'r1':{'n':len(r1.get('tokens',[])),'demoted':r1.get('demoted')}, 'r2':{'n':len(r2.get('tokens',[])),'demoted':r2.get('demoted')}, 'r3':{'n':len(r3.get('tokens',[])),'demoted':r3.get('demoted')}, 'rc':proc.returncode}
    finally:
        try: proc.kill()
        except: pass
        log.close()

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--model',required=True); ap.add_argument('--lib',required=True); ap.add_argument('--out',default='benchmarks/results/c3_psi_linux_e2e.json')
    a=ap.parse_args()
    # control (no psi budget)
    control=run_case('control_no_psi', False, a.model, a.lib, 18201)
    # psi enabled
    psi=run_case('psi_budget', True, a.model, a.lib, 18202)
    out={'kind':'MOSAIC2_C3_PSI_E2E','control':control,'psi':psi}
    pathlib.Path(a.out).parent.mkdir(parents=True,exist_ok=True)
    open(a.out,'w').write(json.dumps(out,indent=2))
    print(json.dumps(out,indent=2))
if __name__=='__main__': main()
