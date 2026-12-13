#include <algorithm>
#include <cassert>
#include <iostream>
using namespace std;
int main(){
 cout<<"n,graphs,ordered_pairs,unreachable,only_full,both_equal,both_threshold_slower,max_finite_lag\n";
 for(int n=2;n<=5;n++){
  int count=1<<(n*(n-1)),miss=0,gap=0,tied=0,late=0,worst=0;
  for(int mask=0;mask<count;mask++){
   int a[5][5],b[5][5],bit=0;
   for(int i=0;i<n;i++)for(int j=0;j<n;j++){
    a[i][j]=i==j?0:(mask>>(bit++)&1?1:99);
    b[i][j]=i>j?99:a[i][j];
   }
   for(int k=0;k<n;k++)for(int i=0;i<n;i++)for(int j=0;j<n;j++){
    a[i][j]=min(a[i][j],a[i][k]+a[k][j]);
    b[i][j]=min(b[i][j],b[i][k]+b[k][j]);
   }
   for(int i=0;i<n;i++)for(int j=i+1;j<n;j++){
    if(a[i][j]==99)miss++;
    else if(b[i][j]==99)gap++;
    else{
      assert(b[i][j]>=a[i][j]);
      worst=max(worst,b[i][j]-a[i][j]);
      if(a[i][j]==b[i][j])tied++;else late++;
    }
   }
  }
  assert(worst==max(n-4,0));
  cout<<n<<','<<count<<','<<count*n*(n-1)/2<<','<<miss<<','<<gap<<','<<tied<<','<<late<<','<<worst<<'\n';
 }
}
