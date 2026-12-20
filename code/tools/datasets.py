"""Create or verify the exact pilot, main and external UOAP inputs. Python 3.9+."""
from pathlib import Path
import argparse, csv, hashlib, random, io, gzip
from run import query, mutate, read_reference, sha

BASE = Path(__file__).resolve().parents[1] / "data"
TABLE = bytes(b"ACGT"[i % 4] for i in range(256))
# Corpus, number of text bytes used, first seed, number of cases, source regimes.
SETS = {
    "pilot": (10_000_000, 1701, 2, ["early", "late"]),
    "main": (100_000_000, 71001, 20, ["random"]),
    "chr1": (100_000_000, 91001, 20, ["random"]),
    "sources": (100_000_000, 91001, 20, ["random"]),
}
def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(2**20), b''):
            h.update(block)
    return h.hexdigest()

def ensure(path, data):
    if path.exists():
        if digest(path) != sha(data):
            raise ValueError(f"existing file differs: {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as f:
            f.write(data)

def restore(group):
    """Only apply this transformation to the pinned original archives."""
    raw=group=='sources'
    archive=BASE/'original'/('sources.100MB.gz' if raw else 'chr1.fna.gz')
    expected=('13c19aad20502bd7c0f232e9061ca57ec19282cbf371551f9c87d5eb492450c9'
              if raw else '191c0c9f25748e67eb251a5cbeb2289e10dadc98746b4ddf0170c559db219a2e')
    if digest(archive)!=expected:
        raise ValueError(f'unexpected archive hash: {archive}')
    with gzip.open(archive,'rb') as stream:
        data=stream.read()
    if raw:
        if len(data)!=104857600: raise ValueError('unexpected corpus length')
        ensure(BASE/'sources',data)
    else:
        header,body=data.split(b'\n',1)
        seq=body.replace(b'\n',b'').upper()
        if not header.startswith(b'>NC_000001.11 ') or len(seq)!=248956422:
            raise ValueError('wrong chromosome')
        if seq[248752513]!=ord('M') or seq[248755121]!=ord('R') or seq.translate(None,b'ACGTN')!=b'MR':
            raise ValueError('unexpected ambiguous positions')
        del data,seq
        clean=body.upper().translate(bytes.maketrans(b'MR',b'NN'))
        ensure(BASE/'chr1.fa',b'>NC_000001.11 GRCh38.p14 UOAP normalized M,R to N\n'+clean)

def prepare(group):
    n, seed0, count, regimes = SETS[group]
    folder = BASE / "datasets" / group
    external = group in ("chr1", "sources")
    raw = group == "sources"
    fields = "dataset text query n m seed sample_seed regime substitutions source_start source_end input_sha256 query_sha256".split()
    index = io.StringIO(newline="")
    w = csv.writer(index,lineterminator="\n")
    w.writerow(fields)
    if external:
        restore(group)
        path = BASE / ("sources" if raw else "chr1.fa")
        t = read_reference(path,not raw,n)
        if len(t) != n:
            raise ValueError("short external reference")
    for seed in range(seed0,seed0+count):
        if not external:
            t = random.Random(seed).randbytes(n).translate(TABLE)
            path = folder/f't{seed}.bin'
            ensure(path,t)
        thash=sha(t)
        for m in (64,256):
            for regime in regimes:
                p,start=query(t,m,regime,random.Random(f'q:{seed}:{m}:{regime}'),raw)
                q=mutate(p,4,random.Random(f'mut:{seed}:{m}:{regime}:4'),raw)
                qp=folder/f'{seed}_{m}_{regime}_4.bin'
                if len(q)!=m or sum(x!=y for x,y in zip(p,q))!=4:
                    raise ValueError('unexpected substitution count')
                ensure(qp,q)
                w.writerow([group,path.relative_to(BASE).as_posix(),qp.relative_to(BASE).as_posix(),
                            n,m,seed,seed+1000000007,regime,4,start,start+m,thash,sha(q)])
    ensure(folder/'queries.csv',index.getvalue().encode('ascii'))
    print(group,'checked',count*2*len(regimes),'queries, n =',n,flush=True)

def check_run(path):
    with (path/'raw.csv').open(encoding='utf8',newline='') as f:
        records=list(csv.DictReader(f))
    if not records or digest(path/'raw.csv')!=(path/'COMPLETE').read_text().strip():
        raise ValueError("run incomplete or modified")
    matches=[]
    for group in SETS:
        idx=BASE/'datasets'/group/'queries.csv'
        if not idx.exists(): continue
        with idx.open(encoding='utf8',newline='') as f:
            expected={(Path(r['query']).stem,r['input_sha256'],r['query_sha256'],r['sample_seed'],r['source_start'])
                      for r in csv.DictReader(f)}
        seen={(r['query'],r['sha256'],r['q_sha256'],r['seed'],r['source']) for r in records}
        if seen==expected:
            matches.append(group)
    if len(matches)!=1: raise ValueError('not an exact match to a fixed dataset')
    print('Exact input hashes, positions and sampling seeds verified:',matches[0])

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sets',nargs='+',choices=SETS,default=list(SETS))
    ap.add_argument('--check-run',type=Path)
    a=ap.parse_args()
    if a.check_run: check_run(a.check_run)
    else:
        for group in a.sets: prepare(group)
