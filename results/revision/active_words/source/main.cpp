#include "search.hpp"
#include <fstream>
#include <iostream>
#include <iomanip>
#include <sstream>
#ifdef __linux__
#include <sys/resource.h>
#endif
using namespace uoap;
using std::string;
static string load(const char* path, size_t limit){
    std::ifstream in(path,std::ios::binary|std::ios::ate);
    if(!in || in.tellg()<0 || size_t(in.tellg())>limit)
        throw std::runtime_error(string("file missing or too large: ")+path);
    string data(size_t(in.tellg()),'\0');
    in.seekg(0);
    if(!in.read(data.data(),data.size())) throw std::runtime_error("read failed");
    return data;
}
static Word number(string s){
    if(s.empty() || s.find_first_not_of("0123456789")!=string::npos)
        throw std::invalid_argument("expected unsigned decimal");
    return std::stoull(s);
}
static int arg(const char* s){
    Word v=number(s);
    if(v>Inf) throw std::invalid_argument("argument overflow");
    return int(v);
}
static string join(const std::vector<int>& a){
    std::ostringstream s;
    for(size_t i=0;i<a.size();++i) s<<(i?";":"")<<a[i];
    return s.str();
}
int main(int argc,char** argv) try {
    if(argc!=12){
        std::cerr<<"usage: uoap METHOD TEXT QUERY BLOCK S FACTOR WAVE THREADS SEED WARMUP REPS\n";
        return 2;
    }
    Config c{argv[1],arg(argv[4]),arg(argv[5]),arg(argv[6]),arg(argv[7]),arg(argv[8]),number(argv[9])};
    int warm=arg(argv[10]), reps=arg(argv[11]);
    if(reps==0 || reps>100000 || warm>100000) throw std::invalid_argument("invalid repeats");
    auto p=load(argv[3],8192),t=load(argv[2],1000000000);
    omp_set_dynamic(0);
    std::cout<<"method,n,m,threads,B,S,factor,G,seed,rep,d,end,start,U,W,sample_end,starts,O,step,blocks,ks,processed,sample_chars,sample_ms,plan_ms,search_ms,merge_ms,total_ms,rss_kib,active_words\n";
    std::cout<<std::fixed<<std::setprecision(6);
    for(int i=-warm;i<reps;++i){
        auto r=run(p,t,c);
        if(i<0) continue;
        long rss=-1;
#ifdef __linux__
        rusage u{};
        if(getrusage(RUSAGE_SELF,&u)==0) rss=u.ru_maxrss;
#endif
        std::cout<<c.method<<','<<t.size()<<','<<p.size()<<','<<r.actual_threads<<','
          <<c.block<<','<<r.starts.size()<<','<<c.factor<<','<<c.wave<<','<<c.seed<<','
          <<i<<','<<r.ans.d<<','<<r.ans.end<<','<<r.start<<','<<r.upper<<','<<r.window<<','
          <<(r.sample.d==Inf?-1:r.sample.end)<<','<<join(r.starts)<<','<<r.overlap<<','
          <<r.step<<','<<r.blocks<<','<<join(r.thresholds)<<','<<r.processed<<','
          <<r.starts.size()*r.window<<','<<r.sample_ms<<','<<r.plan_ms<<','<<r.search_ms
          <<','<<r.merge_ms<<','<<r.total_ms<<','<<rss<<','<<r.active_words<<'\n';
    }
    return 0;
} catch(const std::exception& e){
    std::cerr<<e.what()<<"\n"; return 1;
}
