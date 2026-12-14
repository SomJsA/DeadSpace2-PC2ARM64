/* The bridge's direct calls for the device's hot slots (hot_device_call) against the generic dispatch they bypass
 * (invoke with the generated method pointer): the same native method, the same arguments, the same guest spans and
 * unwrapped objects, the same result and the same exception, for each slot. Built by test_dxvk_hot_slots.py with
 * Visual Studio against the Windows SDK's d3d9.h, from sections of the production bridge.cpp and the generated
 * dispatch; the device is a recording fixture generated from the same header. */
#include <windows.h>
#include <d3d9.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>
#define check(value) do { if(!(value)) { fprintf(stderr,"check line %d: %s\n",__LINE__,#value);fflush(stderr);exit(3); } } while(0)
#include "hot_kind.inc"

struct Call {unsigned slot;std::vector<uint64_t> args;bool operator==(const Call &o)const{return slot==o.slot&&args==o.args;}};
struct Span {uint32_t address,bytes;int write;bool operator==(const Span &o)const{return address==o.address&&bytes==o.bytes&&write==o.write;}};
static std::vector<Call> calls;
static std::vector<Span> spans;
static std::vector<uint32_t> unwraps;
static HRESULT configured;
static bool deny_memory;
static std::vector<uint8_t> guest(1u<<16);
extern "C" void *void_dxvk_guest_memory(uint32_t address,uint32_t bytes,int write) {
  spans.push_back({address,bytes,write});
  if(deny_memory||uint64_t(address)+bytes>guest.size())throw std::runtime_error("fixture guest access");
  return guest.data()+address;
}
extern "C" void *void_dxvk_unwrap_guest(uint32_t value) {
  unwraps.push_back(value);return value?reinterpret_cast<void*>(uintptr_t(0x10000000u)+value):nullptr;
}
template<class T>uint64_t bits(T value) {
  if constexpr(std::is_pointer_v<T>)return uint64_t(reinterpret_cast<uintptr_t>(value));
  else if constexpr(std::is_same_v<T,float>){uint32_t out;memcpy(&out,&value,4);return out;}
  else return uint64_t(uint32_t(value));
}
template<class...A>HRESULT record(unsigned slot,A...args){calls.push_back({slot,{bits(args)...}});return configured;}

struct FixtureDevice final:IDirect3DDevice9 {
#include "hot_device.inc"
};

template<class T>uint32_t wrap(T*);
#include "hot_actual.inc"

struct Outcome {
  std::vector<Call> calls;std::vector<Span> spans;std::vector<uint32_t> unwraps;uint32_t result;std::string error;
  bool operator==(const Outcome &o)const{return calls==o.calls&&spans==o.spans&&unwraps==o.unwraps&&result==o.result&&error==o.error;}
};
static uint32_t generic(FixtureDevice *device,unsigned slot,const uint32_t *args) {
  Context c{Kind::IDirect3DDevice9,static_cast<IDirect3DDevice9*>(device),slot,args};
  switch(slot) {
#include "hot_dispatch.inc"
    default:break;
  }
  check(!"slot without generic dispatch");return 0;
}
static Outcome run(bool direct,unsigned slot,const uint32_t *args,HRESULT result,bool deny) {
  calls.clear();spans.clear();unwraps.clear();configured=result;deny_memory=deny;
  FixtureDevice device;Outcome out{};out.result=0xDEADBEEFu;
  try {
    if(direct){uint32_t value=0;check(hot_device_call(&device,slot,args,value));out.result=value;}
    else out.result=generic(&device,slot,args);
  }catch(const std::exception &e){out.error=e.what();}
  out.calls=calls;out.spans=spans;out.unwraps=unwraps;return out;
}
int main() {
  const unsigned slots[]={
#include "hot_slots.inc"
  };
  const uint32_t patterns[][6]={
    {0,0,0,0,0,0},{1,2,3,4,5,6},{0xFFFFFFFFu,0x80000000u,0x7FFFFFFFu,0x3F800000u,0xFFFFFFFEu,0x12345678u},
    {7,4096,4,16,32,64},{0,4096,0,1,2,3},{3,0,5,0,0,0},{2,60000,1000,0,0,0},{1,4096,0x40000000u,0,0,0},
    {1,4096,0x3FFFFFFFu,0,0,0},{5,0xFFFFFFF0u,1,0,0,0},
  };
  const HRESULT results[]={D3D_OK,D3DERR_INVALIDCALL,HRESULT(1),E_OUTOFMEMORY};
  unsigned cases=0;
  for(unsigned slot:slots)for(const auto &args:patterns)for(HRESULT result:results)for(bool deny:{false,true}) {
    Outcome direct=run(true,slot,args,result,deny),reference=run(false,slot,args,result,deny);
    if(!(direct==reference)){fprintf(stderr,"slot %u differs (args %08x %08x %08x, result %08x, deny %d): direct '%s' %zu calls, generic '%s' %zu calls\n",
      slot,args[0],args[1],args[2],unsigned(result),deny,direct.error.c_str(),direct.calls.size(),reference.error.c_str(),reference.calls.size());return 1;}
    check(direct.calls.size()+(direct.error.empty()?0:1)==1);
    check(direct.calls.empty()||direct.calls[0].slot==slot);
    ++cases;
  }
  FixtureDevice device;uint32_t value=0;const uint32_t zero[6]{};
  for(unsigned slot=0;slot<119;++slot) {
    bool hot=false;for(unsigned s:slots)hot|=s==slot;
    calls.clear();value=0x5A5A5A5Au;bool taken=hot_device_call(&device,slot,zero,value);
    check(taken==hot);if(!hot)check(calls.empty()&&value==0x5A5A5A5Au);
  }
  printf("hot device slots: %u cases identical to the generic dispatch\n",cases);
  return 0;
}
