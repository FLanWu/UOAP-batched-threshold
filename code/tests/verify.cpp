#include "search.hpp"
#include <iostream>
#include <sstream>
using namespace uoap;
using std::string;
using Triple=std::tuple<int,int,int>; // d,end,start
static long long checks=0, runs=0, cases=0;
static void require(bool ok,const char* msg){
    if(!ok) throw std::runtime_error(msg);
    ++checks;
}
// Independent scalar HW DP. Propagate the earliest start on a score tie.
// Save every prefix minimum for checking wave boundaries, even above U.
std::vector<Triple> oracle(View p,View t) {
    int m=int(p.size()), n=int(t.size());
    using Cell=std::pair<int,int>;
    std::vector<Cell> row(m+1);
    for(int i=0;i<=m;++i) row[i]={i,0};
    std::vector<Triple> ans{{m,0,0}};
    for(int j=1;j<=n;++j){
        Cell diag=row[0]; row[0]={0,j};
        for(int i=1;i<=m;++i) {
            Cell old=row[i], up=row[i-1], left=old;
            ++up.first; ++left.first; diag.first+=p[i-1]!=t[j-1];
            row[i]=std::min({up,left,diag}); diag=old;
        }
        ans.push_back(std::min(ans.back(),Triple{row[m].first,j,row[m].second}));
    }
    return ans;
}
static void one(View p,View t,Config c){
    auto o=oracle(p,t);
    int n=int(t.size()), m=int(p.size()), threads=c.threads;
    int U=m;
    Record krec;
    for(auto a:{"M","B0","B1","B2","B3","K","D"}){
        c.method=a;
        c.threads=(c.method=="B0" || c.method=="B1" || c.method=="M")?1:threads;
        try {
            auto r=run(p,t,c); ++runs;
            require(Triple{r.ans.d,r.ans.end,r.start}==o.back(),"distance/coordinates");
            if(c.method=="M" || c.method=="B0") continue;
            if(c.method=="B1") {
                int W=std::min(n,c.factor*m);
                int S=std::min(c.samples,n-W+1);
                require(int(r.starts.size())==S,"sample count");
                int end=Inf;
                for(int j=0;j<S;++j){
                    int x=r.starts[j];
                    require(j*(n-W+1)/S<=x && x<(j+1)*(n-W+1)/S,"stratum");
                    auto [val,e,start]=oracle(p,t.substr(x,W)).back();
                    if(val<U || (val==U && x+e<end)){ U=val; end=x+e; }
                }
                require(S==0 || (r.sample.end==end && r.sample.d==U),"sample witness");
            }
            require(r.upper==U && U>=r.ans.d && U<=m,"U");
            if(c.method=="B1") continue;
            int h=c.block-(c.method=="B2"?2*m-1:m+U-1);
            int end=0,i=0; Word chars=0;
            while(end<n) {
                bool dyn=c.method=="K" || c.method=="D";
                int wave=dyn?i/c.wave:0;
                int pre=wave==0?0:c.block+(wave*c.wave-1)*h;
                int k=dyn?std::min(U,std::get<0>(o.at(pre))):U;
                require(k==r.thresholds.at(wave),"prefix optimum");
                int left=i==0?0:end-(c.method=="B2"?2*m-1:m+(c.method=="D"?k:U)-1);
                end=std::min(n,i==0?c.block:end+h);
                chars+=end-left; ++i;
            }
            require(i==r.blocks && chars==r.processed && h==r.step,"block accounting");
            if(c.method=="K") krec=r;
            if(c.method=="D") require(krec.thresholds==r.thresholds && chars<=krec.processed,"K/D");
        } catch(...) {
            std::cerr<<"FAIL "<<a<<" B="<<c.block<<" S="<<c.samples<<" f="<<c.factor
                     <<" G="<<c.wave<<" threads="<<c.threads<<" seed="<<c.seed
                     <<" P="<<p<<" T="<<t<<"\n";
            throw;
        }
    }
    ++cases;
}
string bin(int len,int x){
    string s(len,'A'); for(int j=0;j<len;++j) if((x>>j)&1) s[j]='B';
    return s;
}
int main() try {
    omp_set_dynamic(0);
    std::cout<<"Compiler "<<__VERSION__<<" OpenMP "<<_OPENMP<<"\n";
    Config c; c.wave=1; c.samples=2; c.factor=1;
    for(int m=1;m<=4;++m) for(int n=m;n<=8;++n)
      for(int p=0;p<(1<<m);++p) for(int t=0;t<(1<<n);++t){
        c.block=2*m; c.seed=cases;
        one(bin(m,p),bin(n,t),c);
      }
    std::cout<<"binary m=1..4 n=m..8: "<<cases<<" pairs\n";
    const long long small=cases;
    std::mt19937_64 gen(221214);
    auto randstr=[&](int n,int sigma){
        string s(n,' '); for(auto& ch:s) ch="ACGTNX"[gen()%sigma]; return s;
    };
    for(int i=0;i<1200;++i){
        int lens[]={1,2,3,7,31,32,63,64,65,96,127,128,129,191,192,193,255,256,257,512};
        int m=lens[i%20], n=m+int(gen()%(9*m+3));
        string p=randstr(m,4), t=randstr(n,6);
        if(i%3!=0){
            string q=p;
            if(i%3==1 && m>=4) {
                q.erase(gen()%m,1); q.insert(gen()%m,1,'X'); q[gen()%m]='N';
            }
            t.replace(gen()%(n-m+1),m,q);
        }
        c.block=2*m+gen()%(m+1); c.seed=gen(); c.samples=gen()%8;
        c.factor=1+gen()%4; c.wave=1+gen()%6; c.threads=(i%4==0?2:1);
        omp_set_schedule(i%3==0?omp_sched_static:i%3==1?omp_sched_dynamic:omp_sched_guided,1);
        one(p,t,c);
    }
    std::cout<<"random fixed seed 221214, 1/2 threads: "<<cases-small<<" pairs\n";
    auto before=cases;
    c.block=8; c.samples=0; c.wave=1; c.threads=2;
    for(int s=0;s<16;++s) for(string x:{"ABCD","ABXCD","ACD","ABXD","ZZZZ"}){
        one("ABCD",string(s,'Z')+x+string(20,'Z'),c);
    }
    c.block=4; c.samples=32; c.factor=2;
    one("AB","AAAAABAB",c); one("AA","BA",c); one("AA","CCCCCCCC",c);
    one("AB","ABABABABABAB",c); one("BB","AAAAAAAAAB",c);
    one(string("\0\xff",2),string("N\0\xff\xfe",4),c);
    c.block=8; c.samples=1; c.factor=1; c.wave=2;
    one("ABCD","ZZZZZZABCDZZZZZZZZZZZZZZZZZZZ",c);
    c.block=128; c.samples=0;
    one(string(64,'A'),string(333,'X'),c);
    c.block=512; c.samples=3;
    one(string(256,'B'),string(4099,'X'),c);
    one(string(256,'A'),string(4099,'A'),c);
    std::cout<<"boundary/indel/tie/repeat/non-ASCII: "<<cases-before<<" pairs\n";
    // Dedicated partial-tail / non-divisible block-step cases (revision 2026-12-22).
    auto before_partial=cases;
    long long partial_single=0, partial_exact=0, partial_nondiv=0, partial_sampled=0;
    auto rand_text=[&](int len, unsigned s){
        string out(len,'A'); unsigned x=s;
        for(char& ch:out){ x=x*1664525u+1013904223u; ch="ACGT"[(x>>24)&3]; }
        return out;
    };
    c.samples=0; c.factor=2; c.threads=2;
    // (a) n < B: a single truncated block.
    for(int m : {1,2,3,4,8,16}){
        c.block=2*m+16;
        for(int n=m; n<c.block; ++n){
            string p=rand_text(m,unsigned(1000+m*101+n));
            string t=rand_text(n,unsigned(2000+m*101+n));
            c.wave=1+(n%3);
            one(p,t,c);
            string planted=rand_text(n,unsigned(3000+m*101+n));
            planted.replace((n-m)/2,m,p);
            one(p,planted,c);
            partial_single+=2;
        }
    }
    // (b) n >= B with U=m and step=7: exact and non-divisible tail lengths.
    for(int m : {2,3,4,8,16,32}){
        c.block=2*m+6; // overlap=2m-1, step=7
        int q=0;
        for(int base : {0,1,2,5,10}) for(int r : {0,1,2,3,6}){
            int n=c.block+base*7+r;
            string p=rand_text(m,unsigned(4000+m*101+n));
            string t=rand_text(n,unsigned(5000+m*101+n));
            c.wave=1+(q%5); ++q;
            one(p,t,c);
            string planted=rand_text(n,unsigned(6000+m*101+n));
            planted.replace(n-m,m,p);
            one(p,planted,c);
            if(r==0) partial_exact+=2; else partial_nondiv+=2;
        }
    }
    // (c) sampled U (samples=1) changes the step and therefore the tail.
    for(int m : {4,16,64}){
        c.block=2*m+6; c.samples=1; c.factor=2;
        for(int i=0;i<21;++i){
            int n=c.block+i*3+(i%2);
            string p=rand_text(m,unsigned(7000+m*101+n));
            string t=rand_text(n,unsigned(8000+m*101+n));
            c.wave=1+(i%4);
            one(p,t,c);
            string planted=rand_text(n,unsigned(9000+m*101+n));
            planted.replace(n-m,m,p);
            one(p,planted,c);
            partial_sampled+=2;
        }
    }
    std::cout<<"partial-tail tests (all PASS): total "<<(cases-before_partial)
             <<" pairs; n<B="<<partial_single<<", n>=B exact="<<partial_exact
             <<", n>=B non-divisible="<<partial_nondiv
             <<", sampled-tail="<<partial_sampled<<"\n";
    require(hw("AAAA","CCCC",2).d==Inf,"threshold miss");
    require(hw("ABCD","ABXCD",1).d==1,"insertion");
    require(hw("ABCD","ACD",1).d==1,"deletion");
    for(int i=0;i<7;++i) {
        Config z; if(i==0) z.block=3; if(i==1) z.threads=0; if(i==2) z.samples=-1;
        if(i==3) z.wave=0;
        if(i==4) z.method="unknown";
        bool rejected=false;
        try {run(i==5?"":"AB",i==6?"A":"AB",z);}
        catch(const std::invalid_argument&){rejected=true;}
        require(rejected,"bad input");
    }
    std::cout<<"PASS pairs="<<cases<<" method_runs="<<runs<<" checks="<<checks<<"\n";
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}

