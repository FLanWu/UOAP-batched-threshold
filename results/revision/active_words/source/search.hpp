#pragma once
#include "edlib.h"
#include <omp.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <limits>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <string_view>
#include <tuple>
#include <vector>

namespace uoap {
using View = std::string_view;
using Word = std::uint64_t;
using Clock = std::chrono::steady_clock;
constexpr int Inf = std::numeric_limits<int>::max();
struct Hit {
    int d = Inf, end = Inf;  // exclusive. Inf denotes no feasible match
    bool operator<(Hit h) const { return std::tie(d,end)<std::tie(h.d,h.end); }
};
struct Config {
    std::string method = "D";
    int block = 262144, samples = 32, factor = 2, wave = 16, threads = 1;
    Word seed = 1;
};
struct Record {
    Hit ans, sample;
    int start = -1, upper = -1, window = 0, overlap = 0, step = 0, blocks = 1;
    int actual_threads = 1;
    Word processed = 0;
    unsigned long long active_words = 0;
    std::vector<int> starts, thresholds;
    double sample_ms = 0, plan_ms = 0, search_ms = 0, merge_ms = 0, total_ms = 0;
};
inline double elapsed(Clock::time_point a, Clock::time_point b) {
    return std::chrono::duration<double,std::milli>(b-a).count();
}
inline void check(View p, View t, const Config& c) {
    const auto& a=c.method;
    if(a!="M" && a!="B0" && a!="B1" && a!="B2" && a!="B3" && a!="K" && a!="D")
        throw std::invalid_argument("unknown method");
    if(p.empty() || p.size()>8192 || t.size()<p.size() || t.size()>1000000000)
        throw std::invalid_argument("require 1 <= m <= 8192, m <= n <= 10^9");
    if(c.block<2*int(p.size()) || c.block>1000000000 || c.samples<0 || c.samples>1000000 ||
       c.factor<1 || c.factor>10000 || c.wave<1 || c.wave>1000000 ||
       c.threads<1 || c.threads>4096)
        throw std::invalid_argument("check B >= 2m, S, factor, wave and threads");
    if((a=="B0" || a=="B1" || a=="M") && c.threads!=1)
        throw std::invalid_argument("serial methods require 1 thread");
}
inline Hit hw(View p, View t, int k, int offset=0, unsigned long long* active=nullptr) {
    edlibResetActiveWords();
    auto cfg=edlibNewAlignConfig(k,EDLIB_MODE_HW,EDLIB_TASK_DISTANCE,nullptr,0);
    auto r=edlibAlign(p.data(),int(p.size()),t.data(),int(t.size()),cfg);
    if (active) *active = edlibGetActiveWords();
    struct Guard { EdlibAlignResult r; ~Guard(){ edlibFreeAlignResult(r); } } g{r};
    if(r.status!=EDLIB_STATUS_OK) throw std::runtime_error("Edlib status");
    int d=r.editDistance;
    if(d==-1 && k>=0) return {};
    if(d<0 || d>int(p.size()) || (k>=0 && d>k)) throw std::runtime_error("invalid score");
    if(d==int(p.size())) return {d,offset}; // empty substring wins the tie
    if(!r.endLocations || r.numLocations<=0) throw std::runtime_error("missing end positions");
    int e=*std::min_element(r.endLocations,r.endLocations+r.numLocations);
    if(e<0 || e>=int(t.size())) throw std::runtime_error("invalid end");
    return {d,offset+e+1};
}

// Independent full-width Myers recurrence. Carry both the multi-word addition
// and the two horizontal shifts. The free top row means zero incoming shift.
inline Hit myers(View p,View t) {
    int m=int(p.size()), w=(m+63)/64, score=m;
    Word high=Word(1)<<((m-1)%64);
    std::vector<Word> peq(256*w), pv(w,~Word(0)), mv(w);
    for(int i=0;i<m;++i) peq[(unsigned char)p[i]*w+i/64]|=Word(1)<<(i%64);
    Hit best{m,0};
    for(int j=0;j<int(t.size());++j){
        Word carry=0, cp=0, cm=0;
        auto eqrow=peq.data()+(unsigned char)t[j]*w;
        for(int b=0;b<w;++b){
            Word v=pv[b], z=mv[b], eq=eqrow[b], xv=eq|z;
            Word a=eq&v, s=a+v, sum=s+carry;
            carry=(s<a)||(sum<s);
            Word xh=(sum^v)|eq, ph=z|~(xh|v), mh=v&xh;
            if(b==w-1) score+=int(bool(ph&high))-int(bool(mh&high));
            Word hp=(ph<<1)|cp, hm=(mh<<1)|cm;
            cp=ph>>63; cm=mh>>63;
            pv[b]=hm|~(xv|hp); mv[b]=hp&xv;
        }
        if(score<best.d) best={score,j+1};
    }
    return best;
}

// Reverse global DP on suffixes ending at e. The longest feasible suffix
// implements the earliest start among ties at the earliest optimal end.
inline int recover(View p,View t, Hit h) {
    int m=int(p.size()), e=h.end;
    if(e==0 && h.d==m) return 0;
    if(h.d<0 || h.d>=m || e<1 || e>int(t.size())) throw std::runtime_error("no match");
    const int limit=std::min(e,m+h.d);
    std::vector<int> row(m+1);
    std::iota(row.begin(),row.end(),0);
    int start=-1;
    for(int j=1;j<=limit;++j) {
        int prev=row[0]; row[0]=j;
        for(int i=1;i<=m;++i){
            int old=row[i];
            row[i]=std::min({old+1,row[i-1]+1,prev+(p[m-i]!=t[e-j])});
            prev=old;
        }
        if(row[m]<h.d) throw std::runtime_error("better suffix than answer");
        if(row[m]==h.d) start=e-j;
    }
    if(start<0) throw std::runtime_error("cannot recover start");
    return start;
}
inline void sample(View p,View t,const Config& c,Record& r) {
    r.upper=int(p.size());
    if(!c.samples) return; // delete the entire pattern
    int n=int(t.size());
    r.window=std::min(n,int(p.size())*c.factor);
    Word count=n-r.window+1, s=std::min<Word>(c.samples,count);
    std::mt19937_64 gen(c.seed);
    for(Word i=0;i<s;++i) {
        Word lo=i*count/s, width=(i+1)*count/s-lo;
        Word x;
        do { x=gen(); } while(x < (-width)%width); // unbiased bounded sample
        int a=int(lo+x%width);
        r.starts.push_back(a);
        r.sample=std::min(r.sample,hw(p,t.substr(a,r.window),-1,a));
    }
    r.upper=r.sample.d;
}
inline Record run(View p,View t,const Config& c) {
    check(p,t,c);
    int m=int(p.size()), n=int(t.size()), B=c.block;
    bool base=c.method=="B0", plain=c.method=="M", full=base || plain || c.method=="B1";
    bool trim=c.method=="D", rolling=trim || c.method=="K";
    auto t0=Clock::now();
    Record r;
    if(!base && !plain) sample(p,t,c,r);
    auto t1=Clock::now();
    std::vector<Hit> hits;
    std::vector<int> lengths;
    int batch=1;
    if(!full){
        r.overlap=(c.method=="B2"?2*m-1:m+r.upper-1);
        r.step=B-r.overlap;
        r.blocks=1+(n>B?1+(n-B-1)/r.step:0);
        if(r.blocks>10000000) throw std::length_error("too many blocks");
        batch=rolling?c.wave:r.blocks;
        hits.resize(r.blocks);
        lengths.resize(r.blocks);
        r.thresholds.resize(1+(r.blocks-1)/batch);
    }
    auto t2=Clock::now();
    if(full){
        unsigned long long aw=0;
        r.ans=plain?myers(p,t):hw(p,t,r.upper,0,&aw);
        r.active_words=aw;
        r.processed=n;
    } else {
        int bound=r.upper;
        std::atomic<bool> error{false};
        std::vector<unsigned long long> active(r.blocks, 0);
        // Same grid of right endpoints for B3, K and D. Wave barriers
        // protect 'bound'. Each worker owns a separate output slot.
        #pragma omp parallel num_threads(c.threads) shared(bound,hits,r,error)
        {
            #pragma omp single
            r.actual_threads=omp_get_num_threads();
            for(int first=0;first<r.blocks;first+=batch) {
                int last=std::min(first+batch,r.blocks);
                const int k=bound;
                #pragma omp for schedule(runtime)
                for(int i=first;i<last;++i){
                    int a=i*r.step;
                    int b=std::min(n,a+B);
                    if(trim && i>0) a+=r.upper-k;
                    lengths[i]=b-a;
                    unsigned long long aw=0;
                    try { hits[i]=hw(p,t.substr(a,b-a),k,a,&aw); active[i]=aw; }
                    catch(...) { error.store(true); }
                }
                #pragma omp single
                {
                    r.thresholds[first/batch]=k;
                    if(rolling) for(int i=first;i<last;++i) bound=std::min(bound,hits[i].d);
                }
            }
        }
        if(error.load() || r.actual_threads!=c.threads)
            throw std::runtime_error("block error or thread allocation mismatch");
        for (unsigned long long x : active) r.active_words += x;
    }
    auto t3=Clock::now();
    if(!full) {
        r.ans=*std::min_element(hits.begin(),hits.end());
        r.processed=std::accumulate(lengths.begin(),lengths.end(),Word(0));
    }
    if(r.ans.d==Inf || (r.upper>=0 && r.ans.d>r.upper)) throw std::runtime_error("bound failure");
    r.start=recover(p,t,r.ans);
    auto t4=Clock::now();
    r.sample_ms=elapsed(t0,t1); r.plan_ms=elapsed(t1,t2);
    r.search_ms=elapsed(t2,t3); r.merge_ms=elapsed(t3,t4); r.total_ms=elapsed(t0,t4);
    return r;
}
}
