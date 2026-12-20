"""Paired benchmark driver. Python >=3.9. No external Python packages."""
import argparse, csv, datetime, hashlib, io, json, os, platform, random
from pathlib import Path
import subprocess, sys

def sha(data):
    return hashlib.sha256(data).hexdigest()

def ints(x):
    return list(map(int,x.split(',')))

def read_reference(path, fasta, length):
    if not fasta:
        with path.open('rb') as f:
            return f.read(length)
    out=bytearray()
    with path.open('rb') as f:
        if not f.readline().startswith(b'>'):
            raise ValueError('expected FASTA header')
        for line in f:
            if line.startswith(b'>'):
                raise ValueError('only one FASTA record allowed')
            line=line.strip().upper()
            if line.translate(None,b'ACGTN'):
                raise ValueError('unexpected FASTA character')
            if len(out)<length:
                out.extend(line[:length-len(out)])
    return bytes(out)

def query(t,m,regime,rng,raw):
    n=len(t)
    if regime=='unrelated':
        return bytes(rng.choice(b'ACGT') for _ in range(m)), -1
    if regime not in ('early','late','random'):
        raise ValueError('unknown regime')
    for _ in range(10000):
        a=rng.randrange(n-m+1)
        if regime!='random':
            delta=rng.randrange((n-m)//10+1)
            a=delta if regime=='early' else n-m-delta
        p=t[a:a+m]
        if raw or b'N' not in p:
            return p,a
    raise ValueError('no clean query window in selected range')

def mutate(p,e,rng,raw):
    q=bytearray(p)
    for i in rng.sample(range(len(q)),e):
        alphabet=b'abcdefghijklmnopqrstuvwxyz' if raw else b'ACGT'
        q[i]=rng.choice(alphabet.replace(bytes([q[i]]),b''))
    return bytes(q)

def capture(cmd):
    try:
        return subprocess.check_output(cmd,text=True,stderr=subprocess.STDOUT,errors='replace')
    except (OSError,subprocess.CalledProcessError):
        return 'unavailable'

def validate(r):
    n,m,d,u,B,O,J,G=[int(r[k]) for k in ('n','m','d','U','B','O','blocks','G')]
    a=r['method']
    if not (0<=int(r['start'])<=int(r['end'])<=n and 0<=d<=m):
        raise ValueError('invalid answer')
    if a not in ('B0','M') and not d<=u<=m:
        raise ValueError('invalid bound')
    count=n
    if a not in ('B0','M','B1'):
        expected=2*m-1 if a=='B2' else m+u-1
        if O!=expected or J!=1+(max(0,n-B)+B-O-1)//(B-O):
            raise ValueError('invalid grid')
        ks=list(map(int,r['ks'].split(';')))
        if len(ks)!=((J+G-1)//G if a in ('K','D') else 1) or ks[0]!=u:
            raise ValueError('invalid trace')
        if ks!=sorted(ks,reverse=True) or ks[-1]<d:
            raise ValueError('invalid threshold')
        count+=(J-1)*O
        if a=='D':
            count-=sum((u-k)*min(G,J-i*G) for i,k in enumerate(ks))
    if count!=int(r['processed']):
        raise ValueError('wrong processed count')
    stages=sum(float(r[x+'_ms']) for x in ['sample','plan','search','merge'])
    if abs(stages-float(r['total_ms']))>0.000004 or float(r['total_ms'])<=0:
        raise ValueError('invalid timer')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--exe',type=Path,default=Path('build/uoap'))
    ap.add_argument('--out',type=Path,required=True)
    inp=ap.add_mutually_exclusive_group()
    inp.add_argument('--fasta',type=Path)
    inp.add_argument('--raw',type=Path)
    inp.add_argument('--frozen-set',choices=('pilot','main','chr1','sources'),
                     help='read packaged inputs and parameters from the named query manifest')
    ap.add_argument('--n',type=int,default=1000000)
    ap.add_argument('--m',type=ints,default=[64,256])
    ap.add_argument('--edits',type=ints,default=[4])
    ap.add_argument('--regimes',default='random')
    ap.add_argument('--threads',type=ints,default=[1,2])
    ap.add_argument('--samples',type=ints,default=[32])
    for opt,val in [('block',262144),('wave',16),('factor',2),('cases',2),
                    ('seed',1701),('reps',10),('warm',1)]:
        ap.add_argument('--'+opt,type=int,default=val)
    ap.add_argument('--schedule',choices=['static','dynamic,1','guided'],default='static')
    a=ap.parse_args()
    if a.frozen_set:
        base=Path(__file__).resolve().parents[1]/'data'
        folder=base/'datasets'/a.frozen_set
        with (folder/'queries.csv').open(encoding='ascii',newline='') as fp:
            supplied={Path(r['query']).stem:r for r in csv.DictReader(fp)}
        with (base/'answers.csv').open(encoding='ascii',newline='') as fp:
            golden={r['query']:(r['d_star'],r['end_exclusive'],r['start'])
                    for r in csv.DictReader(fp) if r['dataset']==a.frozen_set}
        if set(golden)!={r['query'] for r in supplied.values()} or not supplied:
            raise ValueError('query/answer manifest mismatch')
        seeds=sorted({int(r['seed']) for r in supplied.values()})
        a.seed,a.cases=seeds[0],len(seeds)
        a.m=sorted({int(r['m']) for r in supplied.values()})
        a.regimes=','.join(sorted({r['regime'] for r in supplied.values()}))
        a.edits=sorted({int(r['substitutions']) for r in supplied.values()})
        a.n,={int(r['n']) for r in supplied.values()}
        if a.frozen_set=='chr1': a.fasta=base/'chr1.fa'
        if a.frozen_set=='sources': a.raw=base/'sources'
        if len(supplied)!=a.cases*len(a.m)*len(a.regimes.split(','))*len(a.edits):
            raise ValueError('non-rectangular frozen input')
    if not (1<=a.n<=10**9 and 1<=min(a.m)<=max(a.m)<=min(a.n,8192)
            and 0<=min(a.edits)<=max(a.edits)<=min(a.m) and a.block>=2*max(a.m)
            and min(a.threads)>=1 and 1 in a.threads and a.cases>=1
            and 0<=min(a.samples) and min(a.factor,a.wave,a.reps)>=1 and a.warm>=0
            and 0<=a.seed<2**60):
        ap.error('invalid dimensions or missing 1-thread control')
    regimes=a.regimes.split(',')
    for vals in (a.m,a.threads,a.edits,a.samples,regimes):
        if len(set(vals))!=len(vals):
            ap.error('duplicate levels')
    if a.raw and 'unrelated' in regimes:
        ap.error('unrelated is reserved for the four-letter alphabet')
    env=os.environ.copy()
    env.update(OMP_DYNAMIC='FALSE', OMP_SCHEDULE=a.schedule)
    if sys.platform.startswith('linux'):
        env.setdefault('OMP_PLACES','cores')
        env.setdefault('OMP_PROC_BIND','close')
    a.exe=a.exe.resolve(strict=True)
    a.out.mkdir(parents=True,exist_ok=False)
    data=a.out/'inputs'
    data.mkdir()
    kind='fasta' if a.fasta else 'raw' if a.raw else 'synthetic'
    meta=dict(args=vars(a),kind=kind,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              binary_sha256=sha(a.exe.read_bytes()),python=sys.version,system=platform.platform(),
              omp={k:v for k,v in env.items() if k.startswith('OMP_')},
              affinity=sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,
              lscpu=capture(['lscpu']),compiler_on_path=capture(['g++','--version']))
    (a.out/'manifest.json').write_text(json.dumps(meta,default=str,indent=2),encoding='utf8')
    ref=None
    if a.raw or a.fasta:
        ref=read_reference(a.raw or a.fasta,bool(a.fasta),a.n)
        if len(ref)!=a.n:
            raise ValueError('input shorter than n')
        (data/'reference.bin').write_bytes(ref)
    table=bytes(b'ACGT'[i%4] for i in range(256))
    writer=None
    with (a.out/'raw.csv').open('x',newline='',encoding='utf8') as fp:
        for case in range(a.cases):
            seed=a.seed+case
            t=ref
            if t is None and a.frozen_set:
                path=folder/f't{seed}.bin'
                t=path.read_bytes()
            elif t is None:
                t=random.Random(seed).randbytes(a.n).translate(table)
                path=data/f't{seed}.bin'
                path.write_bytes(t)
            else:
                path=data/'reference.bin'
            thash=sha(t)
            for m in a.m:
                for regime in regimes:
                    if not a.frozen_set:
                        rng=random.Random(f'q:{seed}:{m}:{regime}')
                        p,start=query(t,m,regime,rng,bool(a.raw))
                    for e in (a.edits if regime!='unrelated' else [-1]):
                        name=f'{seed}_{m}_{regime}_{e}'
                        if a.frozen_set:
                            src=supplied[name]
                            start=int(src['source_start'])
                            qp=base/src['query']
                            q=qp.read_bytes()
                            if (thash!=src['input_sha256'] or sha(q)!=src['query_sha256']
                                    or len(q)!=m or len(t)!=a.n or int(src['sample_seed'])!=seed+1000000007):
                                raise ValueError('incorrect frozen input: '+name)
                        else:
                            q=mutate(p,max(e,0),random.Random(f'mut:{seed}:{m}:{regime}:{e}'),bool(a.raw))
                            qp=data/(name+'.bin')
                            qp.write_bytes(q)
                        qhash=sha(q)
                        jobs=[('B0',1,0),('M',1,0)]
                        for s in a.samples:
                            jobs.append(('B1',1,s))
                            for nt in a.threads:
                                jobs.extend((method,nt,s) for method in ('B2','B3','K','D')
                                            if s or method!='B2')
                        random.Random('order:'+name).shuffle(jobs)
                        answers=set()
                        traces={}
                        samples={}
                        for order,(method,nt,s) in enumerate(jobs):
                            cmd=[a.exe,method,path,qp,a.block,s,a.factor,a.wave,nt,
                                 seed+1000000007,a.warm,a.reps]
                            proc=subprocess.run(list(map(str,cmd)),env=env,capture_output=True,text=True)
                            if proc.stderr:
                                with (a.out/'stderr.log').open('a',encoding='utf8') as log:
                                    print(cmd,proc.stderr,file=log)
                            if proc.returncode:
                                raise RuntimeError((cmd,proc.stderr))
                            rows=list(csv.DictReader(io.StringIO(proc.stdout)))
                            if len(rows)!=a.reps:
                                raise ValueError('incomplete repeats')
                            for r in rows:
                                validate(r)
                                answers.add((r['d'],r['end'],r['start']))
                                if a.frozen_set and answers!={golden[src['query']]}:
                                    raise ValueError(f'answer mismatch: {method} {name} {answers}')
                                if method in ('K','D'):
                                    if traces.setdefault(s,r['ks'])!=r['ks']:
                                        raise ValueError('K/D trajectory mismatch')
                                if method not in ('M','B0'):
                                    val=r['U'],r['starts'],r['sample_end']
                                    if samples.setdefault(s,val)!=val:
                                        raise ValueError('sampling mismatch')
                                starts=list(map(int,r['starts'].split(';'))) if r['starts'] else []
                                covered=int(any(x<=start and start+m<=x+int(r['W']) for x in starts))
                                r.update(case=case,query=name,kind=kind,edits=e,regime=regime,
                                         source=start,source_covered=covered if start>=0 and starts else '',
                                         sha256=thash,q_sha256=qhash,S_requested=s,order=order,
                                         schedule=a.schedule,**{'input':path.name})
                                if writer is None:
                                    writer=csv.DictWriter(fp,fieldnames=list(r))
                                    writer.writeheader()
                                writer.writerow(r)
                            fp.flush()
                            if len(answers)!=1:
                                raise ValueError(f'disagreement {name}: {answers}')
                        print('checked',name,flush=True)
            del t
    (a.out/'COMPLETE').write_text(sha((a.out/'raw.csv').read_bytes())+'\n',encoding='ascii')
if __name__=='__main__':
    main()
