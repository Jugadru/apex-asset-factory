/* APEX lab adapter; upstream algorithm is unmodified. */
#include "vendor/mikktspace/mikktspace.h"
#include <stddef.h>
#include <stdint.h>
#include <math.h>
#include <string.h>
typedef struct {
    int faces; const float *p,*n,*uv; const int32_t *ids; float *out;
    int bad;
} Mesh;
static Mesh *mesh(const SMikkTSpaceContext *c){return (Mesh*)c->m_pUserData;}
static int faces(const SMikkTSpaceContext *c){return mesh(c)->faces;}
static int verts(const SMikkTSpaceContext *c,int f){(void)c;(void)f;return 3;}
static size_t index_at(const SMikkTSpaceContext *c,int f,int v){
    return (size_t)mesh(c)->ids[3*(size_t)f+(size_t)v];
}
static void pos(const SMikkTSpaceContext *c,float *a,int f,int v){
    memcpy(a,mesh(c)->p+3*index_at(c,f,v),3*sizeof(float));
}
static void norm(const SMikkTSpaceContext *c,float *a,int f,int v){
    memcpy(a,mesh(c)->n+3*index_at(c,f,v),3*sizeof(float));
}
static void uv(const SMikkTSpaceContext *c,float *a,int f,int v){
    memcpy(a,mesh(c)->uv+2*index_at(c,f,v),2*sizeof(float));
}
static void store(const SMikkTSpaceContext *c,const float *t,float sign,int f,int v){
    Mesh *m=mesh(c); float *o=m->out+4*(3*(size_t)f+(size_t)v);
    if(!isnan(o[3]))m->bad=1;
    memcpy(o,t,3*sizeof(float));o[3]=sign;
}
/* inputs are read-only serialized float32; output one tangent/sign per corner. */
int agl_mikk(int nv,int nf,const float *p,const float *n,const float *u,
             const int32_t *ids,float *out){
    if(nv<=0||nf<=0||nf>1000000||!p||!n||!u||!ids||!out)return 0;
    for(size_t i=0;i<3*(size_t)nf;i++)if(ids[i]<0||ids[i]>=nv)return 0;
    for(size_t i=0;i<12*(size_t)nf;i++)out[i]=NAN;
    Mesh m={nf,p,n,u,ids,out,0};
    SMikkTSpaceInterface iface={faces,verts,pos,norm,uv,store,NULL};
    SMikkTSpaceContext ctx={&iface,&m};
    if(!genTangSpaceDefault(&ctx)||m.bad)return 0;
    for(size_t i=0;i<12*(size_t)nf;i++)if(!isfinite(out[i]))return 0;
    return 1;
}
