#pragma once
#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <algorithm>
#define CHECK(x) do { cudaError_t e=(x); if(e!=cudaSuccess){fprintf(stderr,"%s:%d %s\n",__FILE__,__LINE__,cudaGetErrorString(e)); exit(1);} } while(0)
constexpr int W=4096,H=4096,B=16,R=2;
__device__ int clip(int x,int n){return max(0,min(x,n-1));}
// Each thread loads its own 25 neighbours from global memory.
__global__ void naive_blur(const unsigned char* in,unsigned char* out,int rows){
 int x=blockIdx.x*B+threadIdx.x,y=blockIdx.y*B+threadIdx.y;
 if(x>=W||y>=rows)return;
 int s=0; for(int j=-R;j<=R;j++)for(int i=-R;i<=R;i++)s+=in[clip(y+j,rows)*W+clip(x+i,W)];
 out[y*W+x]=s/25;
}
// Input includes halo rows for a band; offset locates its first output row.
__global__ void tiled_blur(const unsigned char* in,unsigned char* out,int input_rows,int output_rows,int offset){
 __shared__ unsigned char tile[B+2*R][B+2*R];
    __shared__ unsigned short horizontal[B+2*R][B];
 int tx=threadIdx.x,ty=threadIdx.y;
 // Warps load neighbouring x coordinates; extra threads load the halo.
 for(int j=ty;j<B+2*R;j+=B)for(int i=tx;i<B+2*R;i+=B){
   int gx=clip(blockIdx.x*B+i-R,W),gy=clip(blockIdx.y*B+j-R+offset,input_rows);
   tile[j][i]=in[gy*W+gx];
 }
 __syncthreads();
 int x=blockIdx.x*B+tx,y=blockIdx.y*B+ty;
 if(x>=W||y>=output_rows)return;
 for(int j=ty;j<B+2*R;j+=B){
    horizontal[j][tx] = tile[j][tx]
        + tile[j][tx+1]
        + tile[j][tx+2]
        + tile[j][tx+3]
        + tile[j][tx+4];
 }
 __syncthreads();

 int sum = horizontal[ty][tx]
         + horizontal[ty+1][tx]
         + horizontal[ty+2][tx]
         + horizontal[ty+3][tx]
         + horizontal[ty+4][tx];

 out[y*W+x]=sum/25;
}
inline float event_ms(cudaEvent_t a,cudaEvent_t b){float ms;CHECK(cudaEventElapsedTime(&ms,a,b));return ms;}
inline void verify(const unsigned char* in,const unsigned char* out){
 // Full comparison against naive output is also done by benchmark.py.
 for(int y: {0,1,1023,1024,2047,2048,3071,3072,4095})for(int x=0;x<W;x+=31){
   int s=0;for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++)s+=in[std::max(0,std::min(H-1,y+j))*W+std::max(0,std::min(W-1,x+i))];
   if(out[y*W+x]!=s/25){fprintf(stderr,"Mismatch at %d,%d\n",x,y);exit(2);}
 }
}
inline int run(int argc,char**argv,int version){
 if(argc!=4){fprintf(stderr,"Usage: binary image.raw output.raw timing.json\n");return 1;}
 const size_t bytes=(size_t)W*H; unsigned char *h_in,*h_out;
 CHECK(cudaMallocHost(&h_in,bytes));CHECK(cudaMallocHost(&h_out,bytes));
 std::ifstream f(argv[1],std::ios::binary); if(!f.read((char*)h_in,bytes)){fprintf(stderr,"Bad image size\n");return 1;}
 cudaDeviceProp prop;CHECK(cudaGetDeviceProperties(&prop,0));
 dim3 block(B,B); float kernel=0,total=0;
 if(version!=2){
   unsigned char *di,*dout;CHECK(cudaMalloc(&di,bytes));CHECK(cudaMalloc(&dout,bytes));
   CHECK(cudaMemcpy(di,h_in,bytes,cudaMemcpyHostToDevice));
   cudaEvent_t a,b;CHECK(cudaEventCreate(&a));CHECK(cudaEventCreate(&b));
   dim3 grid((W+B-1)/B,(H+B-1)/B);
   // Warm-up and then measure one full image kernel.
   if(version==0) naive_blur<<<grid,block>>>(di,dout,H);else tiled_blur<<<grid,block>>>(di,dout,H,H,0);
   CHECK(cudaGetLastError());CHECK(cudaDeviceSynchronize());
   CHECK(cudaEventRecord(a));
   if(version==0) naive_blur<<<grid,block>>>(di,dout,H);else tiled_blur<<<grid,block>>>(di,dout,H,H,0);
   CHECK(cudaGetLastError());CHECK(cudaEventRecord(b));CHECK(cudaEventSynchronize(b));kernel=event_ms(a,b);
   CHECK(cudaMemcpy(h_out,dout,bytes,cudaMemcpyDeviceToHost));CHECK(cudaFree(di));CHECK(cudaFree(dout));CHECK(cudaEventDestroy(a));CHECK(cudaEventDestroy(b));
 }else{
   constexpr int N=4,band=H/N; cudaStream_t streams[N];cudaEvent_t a[N],b[N],done[N],begin,end; unsigned char *di[N],*dout[N];
   CHECK(cudaEventCreate(&begin));CHECK(cudaEventCreate(&end));
   for(int k=0;k<N;k++){CHECK(cudaStreamCreateWithFlags(&streams[k],cudaStreamNonBlocking));CHECK(cudaMalloc(&di[k],(band+4)*W));CHECK(cudaMalloc(&dout[k],band*W));CHECK(cudaEventCreate(&a[k]));CHECK(cudaEventCreate(&b[k]));CHECK(cudaEventCreate(&done[k]));}
   CHECK(cudaDeviceSynchronize());
   // Separate buffers, pinned host memory and two-row halos prevent band seams.
   CHECK(cudaEventRecord(begin));
   for(int k=0;k<N;k++){
     int start=k*band,lo=std::max(0,start-2),hi=std::min(H,start+band+2);auto st=streams[k];
     CHECK(cudaStreamWaitEvent(st,begin));CHECK(cudaMemcpyAsync(di[k],h_in+lo*W,(hi-lo)*W,cudaMemcpyHostToDevice,st));
     CHECK(cudaEventRecord(a[k],st));dim3 grid((W+B-1)/B,(band+B-1)/B);
     tiled_blur<<<grid,block,0,st>>>(di[k],dout[k],hi-lo,band,start-lo);
     CHECK(cudaGetLastError());CHECK(cudaEventRecord(b[k],st));
     CHECK(cudaMemcpyAsync(h_out+start*W,dout[k],band*W,cudaMemcpyDeviceToHost,st));CHECK(cudaEventRecord(done[k],st));
   }
   for(int k=0;k<N;k++)CHECK(cudaStreamWaitEvent(0,done[k]));CHECK(cudaEventRecord(end));CHECK(cudaEventSynchronize(end));total=event_ms(begin,end);
   for(int k=0;k<N;k++){kernel+=event_ms(a[k],b[k]);CHECK(cudaFree(di[k]));CHECK(cudaFree(dout[k]));CHECK(cudaEventDestroy(a[k]));CHECK(cudaEventDestroy(b[k]));CHECK(cudaEventDestroy(done[k]));CHECK(cudaStreamDestroy(streams[k]));}
   CHECK(cudaEventDestroy(begin));CHECK(cudaEventDestroy(end));
 }
 verify(h_in,h_out);std::ofstream output(argv[2],std::ios::binary);output.write((char*)h_out,bytes);
 std::ofstream j(argv[3]);j<<"{\"gpu\":\""<<prop.name<<"\",\"kernel_ms\":"<<kernel;if(version==2)j<<",\"async_ms\":"<<total;j<<"}\n";
 printf("GPU %s: kernel %.4f ms; async total %.4f ms\n",prop.name,kernel,total);
 CHECK(cudaFreeHost(h_in));CHECK(cudaFreeHost(h_out));return 0;
}
