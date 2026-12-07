// AGL-001 microbenchmark only: SoA normal normalization, valid finite inputs.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <random>
#include <vector>
#if (defined(__x86_64__) || defined(__i386__)) && (defined(__GNUC__) || defined(__clang__))
#include <immintrin.h>
#define AGL_X86 1
#else
#define AGL_X86 0
#endif
struct XYZ { std::vector<float> x,y,z; explicit XYZ(size_t n):x(n),y(n),z(n){} };
void scalar(const XYZ& a, XYZ& b, size_t begin=0) {
    for(size_t i=begin;i<a.x.size();++i) {
        float d=std::sqrt((a.x[i]*a.x[i]+a.y[i]*a.y[i])+a.z[i]*a.z[i]);
        b.x[i]=a.x[i]/d;b.y[i]=a.y[i]/d;b.z[i]=a.z[i]/d;
    }
}
#if AGL_X86
__attribute__((target("avx2"))) void avx2(const XYZ& a,XYZ& b) {
    size_t i=0,n=a.x.size();
    for(;i+8<=n;i+=8){
        auto x=_mm256_loadu_ps(a.x.data()+i),y=_mm256_loadu_ps(a.y.data()+i),z=_mm256_loadu_ps(a.z.data()+i);
        auto d=_mm256_sqrt_ps(_mm256_add_ps(_mm256_add_ps(_mm256_mul_ps(x,x),_mm256_mul_ps(y,y)),_mm256_mul_ps(z,z)));
        _mm256_storeu_ps(b.x.data()+i,_mm256_div_ps(x,d));
        _mm256_storeu_ps(b.y.data()+i,_mm256_div_ps(y,d));
        _mm256_storeu_ps(b.z.data()+i,_mm256_div_ps(z,d));
    }
    scalar(a,b,i);
}
#endif
int main() {
    constexpr size_t n=262147;
    XYZ a(n),b(n),c(n);std::mt19937 rng(42);
    std::uniform_real_distribution<float> u(-1,1);
    for(size_t i=0;i<n;++i){a.x[i]=u(rng);a.y[i]=u(rng);a.z[i]=u(rng)+2;}
    auto fn=[](const XYZ& a,XYZ& b){scalar(a,b);};
    void (*chosen)(const XYZ&,XYZ&)=fn;
    bool vectorized=false;
#if AGL_X86
    if(__builtin_cpu_supports("avx2")){chosen=avx2;vectorized=true;}
#endif
    scalar(a,b);chosen(a,c);double error=0,unit=0;
    for(size_t i=0;i<n;++i) {
        error=std::max({error,double(std::abs(b.x[i]-c.x[i])),double(std::abs(b.y[i]-c.y[i])),double(std::abs(b.z[i]-c.z[i]))});
        unit=std::max(unit,std::abs(double(c.x[i])*c.x[i]+double(c.y[i])*c.y[i]+double(c.z[i])*c.z[i]-1));
    }
    auto measure=[&](auto f,XYZ& out){
        std::vector<double> samples; volatile float sink=0;
        for(int j=0;j<11;++j){auto t=std::chrono::steady_clock::now();for(int k=0;k<20;++k){f(a,out);sink=out.x[(k*997)%n];}
            auto e=std::chrono::steady_clock::now();samples.push_back(std::chrono::duration<double,std::milli>(e-t).count()/20);}
        std::sort(samples.begin(),samples.end());return samples[5];
    };
    double s=measure(fn,b),v=measure(chosen,c);
    std::cout<<"{\"vectors\":"<<n<<",\"avx2\":"<<(vectorized?"true":"false")<<",\"max_component_error\":"<<error<<",\"max_unit_squared_error\":"<<unit<<",\"scalar_ms\":"<<s<<",\"selected_ms\":"<<v<<"}\n";
    return error>1e-6||unit>1e-6;
}
