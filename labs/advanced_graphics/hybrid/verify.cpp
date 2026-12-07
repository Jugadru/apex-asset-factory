#include <cmath>
#include <fstream>
#include <iostream>
#include <algorithm>
#include <vector>
#include <cstdint>
int main(int argc,char**argv){if(argc!=3)return 2;std::ifstream a(argv[1],std::ios::binary),b(argv[2],std::ios::binary);unsigned char x[4],y[4];size_t n=0,bad=0;double worst=0;while(a.read((char*)x,4)){if(!b.read((char*)y,4))return 3;if(x[3]<128)continue;double u=x[0]/127.5-1,v=x[1]/127.5-1,w=x[2]/127.5-1,p=y[0]/127.5-1,q=y[1]/127.5-1,r=std::sqrt(std::max(0.,1-p*p-q*q));double den=std::sqrt((u*u+v*v+w*w)*(p*p+q*q+r*r));if(den==0)return 4;double e=std::acos(std::clamp((u*p+v*q+w*r)/den,-1.,1.))*180/std::acos(-1.);worst=std::max(worst,e);bad+=e>1.5;n++;}if(b.peek()!=EOF||!n)return 5;std::cout<<n<<" "<<bad<<" "<<worst<<"\n";}
