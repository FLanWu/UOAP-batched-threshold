"""Exact finite-grid examples, not timings. All indices zero-based."""
from fractions import Fraction
from itertools import product
import math

def grid(n,B,o):
    assert B>o>=0
    j=1+(max(n-B,0)+B-o-1)//(B-o)
    return j,n+(j-1)*o

def coverage(n,L,W,S,a):
    """Probability that at least one sample fully covers fixed [a,a+L)."""
    assert 1<=L<=n and 1<=W<=n and 0<=a<=n-L
    N=n-W+1
    s=min(N,S)
    miss=Fraction(1)
    for i in range(s):
        lo,hi=i*N//s,(i+1)*N//s
        hits=max(0,min(hi,a+1)-max(lo,a+L-W))
        miss*=Fraction(hi-lo-hits,hi-lo)
    return 1-miss

def verify():
    checks=0
    for B in range(1,19):
        for o in range(B):
            for n in range(1,45):
                blocks=[(0,min(n,B))]
                while blocks[-1][1]<n:
                    i=blocks[-1][1]-o
                    blocks.append((i,min(i+B,n)))
                assert grid(n,B,o)==(len(blocks),sum(b-a for a,b in blocks))
                for e in range(1,n+1):
                    a=max(0,e-o-1)
                    assert any(x<=a and e<=y for x,y in blocks)
                checks+=1
    print('grid and maximal interval coverage:',checks)
    checks=0
    for n in range(1,11):
        for w in range(1,n+1):
            size=n-w+1
            for s in range(1,min(size,4)+1):
                cases=list(product(*(range(i*size//s,(i+1)*size//s) for i in range(s))))
                for L in range(1,n+1):
                    for a in range(n-L+1):
                        hits=sum(any(x<=a and a+L<=x+w for x in case) for case in cases)
                        assert coverage(n,L,w,s,a)==Fraction(hits,len(cases))
                        checks+=1
    print('stratified probability against enumeration:',checks)
    print('n m B U J2 J3 C2 C3 saving_pct large_n_pct waves_G16')
    for n,m,B,U in [(10**8,32,262144,0),(10**8,128,262144,64),
                    (10**8,256,262144,0),(10**8,256,262144,128),
                    (10**8,256,1048576,0),(10**8,256,4194304,0),
                    (10**8,256,8192,0),(10**6,256,262144,128)]:
        j2,c2=grid(n,B,2*m-1)
        j3,c3=grid(n,B,m+U-1)
        print(n,m,B,U,j2,j3,c2,c3,'%.8f'%(100*(1-c3/c2)),
              '%.8f'%(100*(m-U)/(B-m-U+1)),math.ceil(j3/16))
    print('n m W S a complete_source_coverage_pct floor_union_bound_pct')
    for n in (10**6,10**7,10**8):
        L=256; W=512; S=32
        print(n,L,W,S,n//2,'%.9f'%(100*coverage(n,L,W,S,n//2)),
              '%.9f'%(100*(W-L+1)/((n-W+1)//S)))
    n,m,B,U,d,G=10**8,256,262144,128,4,16
    J,C=grid(n,B,m+U-1)
    print('Hypothetical k0=128, then k=4: saved', (J-G)*(U-d),
          'pct=%.8f'%(100*(J-G)*(U-d)/C))
if __name__=='__main__':
    verify()
