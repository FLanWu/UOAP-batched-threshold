"""Small integration fixtures only. Generates no publishable performance data."""
from pathlib import Path
import csv, math, os, subprocess, sys, tempfile, xml.etree.ElementTree as ET
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'tools'))
import run
from summarize import summarize, interval, quant

def must_fail(func):
    try:
        func()
    except ValueError:
        return
    raise AssertionError("expected ValueError")

def main():
    exe=Path(sys.argv[1]).resolve(strict=True)
    assert interval([1.25]*10)==[1.25,1.25]
    assert interval([1]*9)==['','']
    assert quant([1,2,3,4],.75)==3.25
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)
        fasta=work/'small.fa'
        fasta.write_bytes(b'>x\nacgt\n>y\nNNAA\n')
        must_fail(lambda:run.read_reference(fasta,True,4))
        fasta.write_bytes(b'>x\n'+b'acgt\n'*1024)
        assert run.read_reference(fasta,True,19)==(b'ACGT'*5)[:19]
        raw=work/'bytes'
        raw.write_bytes(bytes(range(256))*16)
        assert run.read_reference(raw,False,7)==bytes(range(7))
        for tag,extra in [('synthetic',[]),('fasta',['--fasta',str(fasta)]),('raw',['--raw',str(raw)])]:
            root=work/tag
            cmd=[sys.executable,str(base/'tools/run.py'),'--out',str(root),'--exe',str(exe),
                 '--n','4096','--m','65','--block','160','--wave','3','--samples','0,4',
                 '--regimes','early,late,unrelated' if not extra else 'random',
                 '--threads','1,2','--cases','1','--reps','2','--warm','1',*extra]
            subprocess.run(cmd,check=True)
            summarize(root)
            with (root/'raw.csv').open() as f:
                records=list(csv.DictReader(f))
            assert len(records)==(108 if not extra else 36)
            with (root/'paired.csv').open() as f:
                paired=list(csv.DictReader(f))
            assert all(float(r['median_scan_saving'])>=0 for r in paired if r['ratio']=='K_over_D')
            for svg in root.glob('*.svg'):
                ET.parse(svg)
            must_fail(lambda:run.validate(dict(records[0],processed=1)))
            with (root/'raw.csv').open('a') as f:
                f.write('broken')
            must_fail(lambda:summarize(root))
            print('PASS',tag,len(records),'rows, including negative controls')
if __name__=='__main__':
    main()
