// Input contract in schedules.py. Every mode sees the same requests and frozen edges.
#include <algorithm>
#include <array>
#include <cassert>
#include <iostream>
#include <string>
using namespace std;
enum Mode {Union,Direct,Threshold,Bucket2,Minimum,Bitmap,Home,Center};
const char* modeName[]={"union","direct","threshold","bucket2","minimum","bitmap","home","center"};
const char* topoName[]={"ring","contact","none","mesh","aligned"};
int docs,rel,rot[120],gold[120],asks[4][30],p[4],net[5][10];
struct Map {unsigned char ev[4][120]{}; bool bill[4][120]{};};
struct Result {
    int distinct=0, hit=0, pass=0, over=0, avoid=0, records=0, healed=0, healed_hit=0;
    array<bool,120> decision{};
};
int ranker(int i,int f){return (4+p[i]-rot[f])%4;}
bool edge(int mask,int i,int j){return (mask>>(i*4+j))&1;}
Result trial(Mode mode, int* edges, int q) {
  int B=4*q, used[4]{}, req=0;
  bool approved[120]{}, reconciled[120]{};
  Map L; Result out;
  for (int r=0;r<10;++r){
    int mask=edges[r];
    for(int i=0;i<4;++i)for(int b=0;b<3;++b){
      int f=asks[i][r*3+b]; if(f<0)continue;
      int k=ranker(i,f);
      bool ok=L.ev[i][f]!=0, feasible=approved[f]||out.distinct<B;
      if(mode==Center) ok=feasible;
      else if(!ok){
        int issuer=i;
        if(mode==Home){
          issuer=0;while(ranker(issuer,f)!=0)++issuer;
          if(issuer!=i&&!(edge(mask,i,issuer)&&edge(mask,issuer,i)))issuer=-1;
        }
        if(issuer>=0){
          if(L.ev[issuer][f])ok=true;
          else if(used[issuer]<q){
            ++used[issuer]; L.bill[issuer][f]=true; ok=true;
            L.ev[issuer][f]=mode==Bitmap ? (1<<k) :
                (mode==Minimum||mode==Bucket2 ? k+1 : 1);
          }
          if(mode==Home && ok)L.ev[i][f]=1;
        }
      }
      if(r>=8&&!reconciled[f]&&out.healed<B){reconciled[f]=true;++out.healed;out.healed_hit+=gold[f];}
      out.decision[req++]=ok;
      out.avoid+=!ok&&feasible;
      if(ok){
        ++out.pass;
        if(!approved[f]){approved[f]=true;++out.distinct;out.hit+=gold[f];}
      }
      assert(out.distinct<=B);
    }
    if(r==7){copy(approved,approved+docs,reconciled);out.healed=out.distinct;out.healed_hit=out.hit;}
    if(mode==Center)continue;
    Map old=L;
    for(int i=0;i<4;++i)for(int j=0;j<4;++j)if(edge(mask,i,j)){
      for(int f=0;f<docs;++f){
        int a=old.ev[i][f]; if(!a)continue;
        ++out.records;
        int t=ranker(j,f), src=ranker(i,f), x=L.ev[j][f];
        bool drop=false;
        if(mode==Bitmap){x|=a;drop=(x&((1<<t)-1))!=0;}
        else if(mode==Minimum||mode==Bucket2){
          int v=a-1; drop=v<t;
          if(mode==Bucket2){int end=(v/2)*2+1;v=(v<=t ? min(t,end):end);}
          x=x?min(x,v+1):v+1;
        } else if(mode==Direct || mode==Threshold){
          // 1=certified, 2=known without certificate. Direct only sends own live charge.
          drop=(mode==Direct?old.bill[i][f]:a==1)&&src<t;
          x=(x==1||drop)?1:2;
        } else x=1;
        if(drop&&L.bill[j][f]){ L.bill[j][f]=false;--used[j]; }
        L.ev[j][f]=x;
      }
    }
    int nBill=0;
    for(int i=0;i<4;++i){assert(used[i]>=0&&used[i]<=q);nBill+=used[i];}
    for(int f=0;f<docs;++f){
      bool covered=false;
      for(int i=0;i<4;++i)covered|=L.bill[i][f];
      assert(approved[f]==covered);
    }
    out.over=nBill-out.distinct;assert(out.over>=0);
  }
  if(mode==Minimum||mode==Bitmap){
    for(int f=0;f<docs;++f)if(approved[f]){
      int best=4;
      for(int i=0;i<4;++i)if(L.ev[i][f])
        best=min(best,mode==Bitmap?__builtin_ctz((int)L.ev[i][f]):L.ev[i][f]-1);
      int charges=0;
      for(int i=0;i<4;++i)charges+=(ranker(i,f)==best&&L.bill[i][f]);
      assert(charges==1);
    }
  }
  return out;
}
int main(){
  ios::sync_with_stdio(false);cin.tie(nullptr);
  string name;int ix;
  cout<<"dataset,query,rep,topology,q,method,requests,unique,relevant,edges,distinct,hits,accepted,extra,avoidable,records,after8,after8hits\n";
  while(cin>>name>>ix>>docs>>rel){
    assert(docs<=120&&rel>0);
    for(int f=0;f<docs;++f)cin>>rot[f];
    for(int f=0;f<docs;++f)cin>>gold[f];
    int count=0;for(auto &a:asks)for(auto &f:a){cin>>f;count+=f>=0;}
    for(int rep=0;rep<12;++rep){
      for(int &i:p)cin>>i;
      for(int l=0;l<2;++l)for(int &m:net[l])cin>>m;
      for(int r=0;r<10;++r){
        net[3][r]=net[4][r]=0;
        for(int i=0;i<4;++i)for(int j=0;j<4;++j){
          if(i!=j)net[3][r]|=1<<(i*4+j);
          if((p[i]+1)%4==p[j])net[4][r]|=1<<(i*4+j);
        }
      }
      assert(cin);
      for(int top=0;top<5;++top)for(int q:{3,6,10,18,30}){
        int ne=0;for(auto m:net[top])ne+=__builtin_popcount(m);
        Result scores[8];
        for(int k=0;k<8;++k){
          auto v=trial(Mode(k),net[top],q);scores[k]=v;
          if(k==Center)assert(v.distinct==min(4*q,docs));
          cout<<name<<','<<ix<<','<<rep<<','<<topoName[top]<<','<<q<<','<<modeName[k]<<','<<count<<','<<docs<<','<<rel<<','<<ne<<','<<v.distinct<<','<<v.hit<<','<<v.pass<<','<<v.over<<','<<v.avoid<<','<<v.records<<','<<v.healed<<','<<v.healed_hit<<'\n';
        }
        assert(scores[Minimum].decision==scores[Bitmap].decision);
        assert(scores[Minimum].over==scores[Bitmap].over);
        if(top==4||top==3)assert(scores[Threshold].decision==scores[Minimum].decision);
        if(top==2)assert(scores[Union].decision==scores[Minimum].decision);
      }
    }
  }
}
