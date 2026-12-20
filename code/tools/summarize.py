"""Produce case statistics, across-query paired contrasts and SVG scaling plots."""
import csv, random, statistics, sys
from collections import defaultdict
from pathlib import Path
from html import escape
from run import sha, validate

def quant(xs,q):
    x=sorted(xs)
    i=q*(len(x)-1)
    j=int(i)
    return x[j]+(i-j)*(x[min(j+1,len(x)-1)]-x[j])

def report(x):
    return [quant(x,q) for q in (.25,.50,.75)]

def interval(x):
    if len(x)<10:
        return ['','']
    gen=random.Random(20261214)
    draws=[statistics.median(gen.choices(x,k=len(x))) for _ in range(5000)]
    return [quant(draws,q) for q in (.025,.975)]

def write(path,head,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        w.writerow(head)
        w.writerows(rows)

def plot(path,caption,series):
    threads=sorted(set(p for line in series.values() for p in line))
    xs={p:80+490*i/max(1,len(threads)-1) for i,p in enumerate(threads)}
    ymax=max(1.0,max(v for line in series.values() for v in line.values()))*1.08
    y=lambda v:328-245*v/ymax
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="740" height="395">',
         '<rect width="100%" height="100%" fill="white"/>',
         '<g font-family="Arial,sans-serif" font-size="14" fill="#24354b">',
         f'<text x="36" y="32" font-size="19">{escape(caption)}</text>',
         '<text x="32" y="60">Median self-speedup</text>',
         '<text x="291" y="380">Threads</text>']
    for i in range(6):
        val=i*ymax/5
        out.append(f'<path d="M70 {y(val)} H595" stroke="#d8dce1"/><text x="20" y="{y(val)+4}">{val:.2f}</text>')
    for p,x in xs.items():
        out.append(f'<text x="{x-5}" y="351">{p}</text>')
    for i,(label,line) in enumerate(sorted(series.items())):
        color=['#18726f','#a7482c','#1e4194','#854883'][i%4]
        points=' '.join(f'{xs[p]},{y(v)}' for p,v in sorted(line.items()))
        out.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.2"/>')
        for p,v in line.items():
            out.append(f'<circle cx="{xs[p]}" cy="{y(v)}" r="4" fill="{color}"/>')
        out.append(f'<text fill="{color}" x="640" y="{104+26*i}">{escape(label)}</text>')
    path.write_text('\n'.join(out+['</g></svg>']),encoding='utf8')

def summarize(root):
    src=root/'raw.csv'
    if sha(src.read_bytes())!=(root/'COMPLETE').read_text().strip():
        raise ValueError('incomplete or changed raw.csv')
    groups=defaultdict(list)
    with src.open(encoding='utf8',newline='') as f:
        for r in csv.DictReader(f):
            validate(r)
            groups[(r['query'],r['method'],int(r['threads']),int(r['S_requested']))].append(r)
    med={k:statistics.median(float(r['total_ms']) for r in records) for k,records in groups.items()}
    indiv=[]
    temp=defaultdict(list)
    contrasts=defaultdict(list)
    for (q,a,p,s),rs in sorted(groups.items()):
        r=rs[0]
        n=int(r['n'])
        tags=[r[k] for k in ('kind','n','m','regime','edits')]
        key=tuple(tags+[s,a,p])
        timings=[float(x['total_ms']) for x in rs]
        center=med[q,a,p,s]
        speed=med[q,a,1,s]/center
        ratio=med[q,'B0',1,0]/center
        sample=statistics.median(float(x['sample_ms']) for x in rs)
        mem=max(int(x['rss_kib']) for x in rs)
        slack=int(r['U'])-int(r['d']) if int(r['U'])>=0 else ''
        repeat=(int(r['processed'])-n)/n
        indiv.append([q,*key,r['d'],slack,r['source_covered'],len(rs),*report(timings),
                      n/(1000*center),repeat,sample/center if int(r['S']) else 0,
                      mem if mem>=0 else '',ratio,speed,speed/p])
        temp[key].append((center,speed,ratio,repeat,speed/p))
        def pair(label,other,nt,ss):
            base=med[q,other,nt,ss]
            prev=groups[q,other,nt,ss][0]
            save=1-int(r['processed'])/int(prev['processed'])
            contrasts[tuple(tags+[s,label,p])].append((base/center,save))
        if a=='B1':
            pair('B0_over_B1','B0',1,0)
        if a=='B3' and s:
            pair('B2_over_B3','B2',p,s)
        if a=='K':
            pair('B3_over_K','B3',p,s)
        if a=='D':
            pair('K_over_D','K',p,s)
            pair('B3_over_D','B3',p,s)
            pair('B1_over_D','B1',1,s)
            pair('B0_over_D','B0',1,0)
            pair('M_over_D','M',1,0)
            if s and (q,'D',p,0) in med:
                pair('D0_over_D','D',p,0)
    tag=['kind','n','m','regime','edits','S_requested']
    head=tag+['method','threads']
    write(root/'per_query.csv',['query',*head,'d','slack','covered','reps','p25_ms','median_ms',
          'p75_ms','Mchar_s','redundancy','sample_fraction','max_rss_kib','vs_B0','self_speedup','efficiency'],indiv)
    rows=[]
    plots=defaultdict(lambda:defaultdict(dict))
    for k,v in sorted(temp.items()):
        times,speeds,ratios,dup,eff=zip(*v)
        rows.append([*k,len(v),*report(times),statistics.median(speeds),statistics.median(ratios),
                     statistics.median(dup),statistics.median(eff)])
        if k[-2] in ('B2','B3','K','D'):
            plots[k[:-2]][k[-2]][k[-1]]=statistics.median(speeds)
    write(root/'summary.csv',head+['queries','p25_ms','median_ms','p75_ms','self_speedup','vs_B0',
          'redundancy','efficiency'],rows)
    rows=[]
    for k,v in sorted(contrasts.items()):
        ratios,saved=zip(*v)
        rows.append([*k,len(v),*report(ratios),*interval(ratios),statistics.median(saved)])
    write(root/'paired.csv',tag+['ratio','threads','queries','p25','median','p75','lo95','hi95',
          'median_scan_saving'],rows)
    for k,lines in plots.items():
        title=f'{k[0]}   n={k[1]}   m={k[2]}   {k[3]}   edits={k[4]}   S={k[5]}'
        plot(root/('scale_'+'_'.join(map(str,k))+'.svg'),title,lines)
    print('OK',len(indiv),'query-method groups;',len(rows),'contrasts;',len(plots),'plots')

if __name__=='__main__':
    summarize(Path(sys.argv[1]))
