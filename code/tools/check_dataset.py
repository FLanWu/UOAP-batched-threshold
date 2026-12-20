"""Cross-check frozen inputs with Edlib HW and independent full Myers, no timing report."""
from pathlib import Path
from datasets import BASE, SETS
from run import sha,read_reference
import tempfile,subprocess,csv,io,argparse

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--exe',type=Path,default=Path('build/uoap'))
    ap.add_argument('--all',action='store_true',help='check all 128 queries instead of 14')
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    exe=a.exe.resolve(strict=True)
    with tempfile.TemporaryDirectory() as tmp, a.out.open('x',newline='',encoding='ascii') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow(['dataset','query','d_star','start','end_exclusive','methods'])
        for group in SETS:
            folder=BASE/'datasets'/group
            with (folder/'queries.csv').open(encoding='ascii',newline='') as stream:
                records=list(csv.DictReader(stream))
            if not a.all and group!='pilot': records=records[:2]
            prev=None
            for r in records:
                input_path=BASE/r['text']
                if prev!=input_path:
                    t=read_reference(input_path,group=='chr1',int(r['n']))
                    th=sha(t)
                    txt=Path(tmp)/'target.bin'
                    txt.write_bytes(t)
                    prev=input_path
                qp=BASE/r['query']
                if th!=r['input_sha256'] or sha(qp.read_bytes())!=r['query_sha256']:
                    raise ValueError('hash mismatch')
                ans=set()
                for m in ('M','B0'):
                    cmd=[str(exe),m,str(txt),str(qp),'262144','0','2','16','1',r['sample_seed'],'0','1']
                    data=subprocess.check_output(cmd,text=True)
                    item,=csv.DictReader(io.StringIO(data))
                    ans.add(tuple(int(item[k]) for k in ['d','start','end']))
                if len(ans)!=1: raise ValueError('disagreement '+r['query'])
                d,start,end=ans.pop()
                if not 0<=d<=int(r['substitutions']) or not 0<=start<=end<=int(r['n']):
                    raise ValueError('invalid answer')
                wr.writerow([group,r['query'],d,start,end,'M+B0'])
                f.flush()
            print('PASS',group,len(records),flush=True)
if __name__=='__main__':
    main()
