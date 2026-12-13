// C++17. Rotating partial snapshots. Lengths model byte-packed frames; see codec.py.
#include <algorithm>
#include <cassert>
#include <vector>
#include <string>
#include <iostream>
#include <random>
#include <cstdint>
#include <numeric>
using namespace std;
const int R=12,Q=6;
struct RNG{
 mt19937 g;
 explicit RNG(int seed):g(seed){}
 int draw(int n){uint32_t a=uint32_t(-uint32_t(n))%n,t;do t=g();while(t<a);return t%n;}
 void mix(vector<int>&s){for(int k=(int)s.size();k>1;--k)swap(s[k-1],s[draw(k)]);}
};
using edges=vector<vector<pair<int,int>>>;
enum M {Union,Direct,Bit,K3,K7,Min,Map};
string name[]={"union","direct","threshold","k3","k7","minimum","bitmap"};
int n,D;
vector<vector<int>> req;
vector<int> rot;
int rankof(int i,int f){return (i+n-rot[f])%n;}
struct Node{
 vector<uint32_t> e;
 vector<char> pay;
 vector<int> known;
 int used=0;
 Node():e(D),pay(D){}
};
struct Score{
 int accepted=0,distinct=0,extra=0,avoid=0;
 long long bytes=0,records=0,frames=0,partial=0;
 int bits=0;
 vector<char> choices;
 vector<int> charge;
};
int bits(int k){int a=0;while((1<<a)<k)a++;return a;}
Score play(const edges&G,int cap,int mode){
 int k=mode==K3?3:(mode==K7?min(n,7):(mode==Bit?1:n));
 int w=mode==Map?n:(mode==Union?0:(mode==Direct?1:bits(min(k+1,n))));
 auto cost=[&](int l){return 49+8*l+(l*w+7)/8;};
 Score z;z.bits=w;
 int lim=Q*n;
 if(cap>0){lim=0;while(cost(lim+1)<=cap)++lim;}
 vector<Node> v(n);vector<int> owner(D),issued(D,n),cursor(n*n);
 for(int t=0;t<R;++t){
  for(int i=0;i<n;++i)for(int b=0;b<2;b++){
   int f=req[i][2*t+b];Node&a=v[i];bool ok=a.e[f]!=0;
   bool feasible=owner[f]||z.distinct<n*Q;
   if(!ok&&a.used<Q){
    ok=true;int r=rankof(i,f);a.e[f]=mode==Map?uint32_t(1)<<r:r+1;
    a.known.push_back(f);a.pay[f]=1;a.used++;
    if(!owner[f]++)z.distinct++;
    issued[f]=min(issued[f],r);
   }
   z.accepted+=ok;z.avoid+=!ok&&feasible;z.choices.push_back(ok);
   assert(a.used<=Q&&z.distinct<=n*Q);
  }
  auto snap=v;
  for(auto pair:G[t]){
   int i=pair.first,j=pair.second;const Node&a=snap[i];Node&b=v[j];
   int size=a.known.size(),m=min(lim,size);int&start=cursor[i*n+j];
   z.bytes+=cost(m);z.records+=m;z.frames++;z.partial+=m<size;
   assert(!cap||cost(m)<=cap);
   for(int p=0;p<m;++p){
    int f=a.known[(start+p)%size];int r=rankof(j,f);auto x=a.e[f];auto&y=b.e[f];
    if(!y)b.known.push_back(f);
    bool drop=false;
    if(mode==Map){y|=x;drop=y&((uint32_t(1)<<r)-1);}
    else if(mode==Union||mode==Direct){
     drop=(mode==Direct&&a.pay[f]&&rankof(i,f)<r);y=1;
    }else{
     int u=int(x)-1;drop=u<r;
     int last=((u*k/n+1)*n-1)/k; // inclusive endpoint under floor(rank*k/n)
     int val=(u<=r?min(r,last):last)+1;
     if(!y||int(y)>val)y=val;
    }
    if(drop&&b.pay[f]){b.pay[f]=0;--b.used;assert(--owner[f]>=1);}
   }
   if(size)start=(start+m)%size;
  }
  int sum=0;for(auto& a:v){assert(a.used>=0&&a.used<=Q);sum+=a.used;z.charge.push_back(a.used);}
  assert(sum>=z.distinct&&sum<=n*Q);
 }
 for(int f=0;f<D;f++)if(issued[f]<n){
  assert(v[(issued[f]+rot[f])%n].pay[f]);
 }
 z.extra=accumulate(owner.begin(),owner.end(),0)-z.distinct;
 return z;
}
int main(){
 cout<<"n,shared_pct,topology,cap,seed,method,bits,distinct,accepted,avoidable,extra,frames,partial,records,bytes\n";
 for(int nn:{4,8,16,32})for(int s=0;s<=24;s+=6)for(int seed=0;seed<40;seed++){
  n=nn;D=s+(24-s)*n;req.assign(n,{});rot.resize(D);
  RNG rng(20261213+seed+100*s+10000*n);for(auto&r:rot)r=rng.draw(n);
  for(int i=0;i<n;++i){
   for(int j=0;j<24;++j)req[i].push_back(j<s?j:s+(24-s)*i+(j-s));
   rng.mix(req[i]);
  }
  vector<edges> net(7,edges(R));RNG r(737313+seed+100*n);
  for(int t=0;t<R;t++){
   vector<int> order(n);iota(order.begin(),order.end(),0);r.mix(order);
   for(int i=0;i<n;i++){
    int chance=r.draw(4);
    for(int p=1;p<=4;p++)if(chance<p)net[p][t].push_back({order[i],order[(i+1)%n]});
    net[5][t].push_back({i,(i+1)%n});
    for(int j=0;j<n;j++)if(i!=j)net[6][t].push_back({i,j});
   }
  }
  for(int top=0;top<=6;top++)for(int cap:{0,128,512}){
   if(cap&&top>=5)continue;
   vector<Score> all;
   for(int mode=Union;mode<=Map;mode++){
    auto z=play(net[top],cap,mode);all.push_back(z);
    string type=top<5?"p"+to_string(top*25):(top==5?"aligned":"mesh");
    cout<<n<<','<<s*100/24<<','<<type<<','<<cap<<','<<seed<<','<<name[mode]<<','<<z.bits<<','<<z.distinct<<','<<z.accepted<<','<<z.avoid<<','<<z.extra<<','<<z.frames<<','<<z.partial<<','<<z.records<<','<<z.bytes<<'\n';
   }
   if(!cap){assert(all[Min].choices==all[Map].choices&&all[Min].charge==all[Map].charge);}
   if(top==0||top>=5){assert(all[Min].choices==all[Bit].choices&&all[Min].charge==all[Bit].charge);}
   if(!s||top==0)assert(all[Union].choices==all[Min].choices);
  }
 }
}
