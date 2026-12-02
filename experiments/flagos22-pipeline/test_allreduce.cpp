#include "flagcx.h"
#include <mpi.h>
#include <cmath>
#include <cstdio>
#include <vector>

#define CHECK(call) do { int rc=(int)(call); if(rc!=0) { \
  std::fprintf(stderr,"FAIL line=%d rc=%d\n",__LINE__,rc); \
  MPI_Abort(MPI_COMM_WORLD,rc); } } while(0)

int main(int argc,char**argv) {
  MPI_Init(&argc,&argv);
  int rank,size; MPI_Comm_rank(MPI_COMM_WORLD,&rank); MPI_Comm_size(MPI_COMM_WORLD,&size);
  if(size!=2) { MPI_Abort(MPI_COMM_WORLD,98); }
  flagcxDeviceHandle_t dev; CHECK(flagcxDeviceHandleInit(&dev));
  int count; CHECK(dev->getDeviceCount(&count));
  if(count!=2) { MPI_Abort(MPI_COMM_WORLD,97); }
  CHECK(dev->setDevice(rank));
  flagcxUniqueId id;
  if(rank==0) CHECK(flagcxGetUniqueId(&id));
  MPI_Bcast(&id,sizeof(id),MPI_BYTE,0,MPI_COMM_WORLD);
  flagcxComm_t comm; CHECK(flagcxCommInitRank(&comm,size,&id,rank));
  flagcxStream_t stream; CHECK(dev->streamCreate(&stream));
  for(int n: {1,257,65536}) {
    std::vector<float> input(n),output(n);
    for(int i=0;i<n;++i) input[i]=(float)((rank+1)*(i%17-8));
    void *send=nullptr,*recv=nullptr;
    CHECK(dev->deviceMalloc(&send,n*sizeof(float),flagcxMemDevice,nullptr));
    CHECK(dev->deviceMalloc(&recv,n*sizeof(float),flagcxMemDevice,nullptr));
    CHECK(dev->deviceMemcpy(send,input.data(),n*sizeof(float),flagcxMemcpyHostToDevice,nullptr));
    for(int round=0;round<3;++round) {
      CHECK(flagcxAllReduce(send,recv,n,flagcxFloat,flagcxSum,comm,stream));
      CHECK(dev->streamSynchronize(stream));
      CHECK(dev->deviceMemcpy(output.data(),recv,n*sizeof(float),flagcxMemcpyDeviceToHost,nullptr));
      for(int i=0;i<n;++i) if(output[i] != 3.0f*(i%17-8)) {
        std::fprintf(stderr,"Mismatch rank=%d n=%d i=%d got=%g expected=%g\n",rank,n,i,output[i],3.0f*(i%17-8));
        MPI_Abort(MPI_COMM_WORLD,99);
      }
    }
    CHECK(dev->deviceFree(send,flagcxMemDevice,nullptr));
    CHECK(dev->deviceFree(recv,flagcxMemDevice,nullptr));
    if(rank==0) std::printf("PASS allreduce ranks=2 count=%d repeats=3\n",n);
  }
  CHECK(dev->streamDestroy(stream)); CHECK(flagcxCommDestroy(comm));
  CHECK(flagcxDeviceHandleFree(dev)); MPI_Finalize();
  return 0;
}
