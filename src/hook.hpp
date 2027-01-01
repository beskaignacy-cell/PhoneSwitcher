#pragma once
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <stdint.h>
#include <string.h>

// The game loader and SDK are external dependencies. Zig/MinGW uses the
// x64 Windows calling convention, but requires MSVC's decorated import names.
using Handler = void (*)(DWORD, WORD, BYTE, BOOL, BOOL, BOOL, BOOL);
#ifdef SWITCHER_TEST
#define SHV(symbol)
#define IMP
#elif defined(__GNUC__)
#define SHV(symbol) __asm__(symbol)
#define IMP __declspec(dllimport)
#else
#define SHV(symbol)
#define IMP __declspec(dllimport)
#endif
IMP void scriptRegister(HMODULE, void(*)()) SHV("?scriptRegister@@YAXPEAUHINSTANCE__@@P6AXXZ@Z");
IMP void scriptUnregister(HMODULE) SHV("?scriptUnregister@@YAXPEAUHINSTANCE__@@@Z");
IMP void scriptWait(DWORD) SHV("?scriptWait@@YAXK@Z");
IMP void keyboardHandlerRegister(Handler) SHV("?keyboardHandlerRegister@@YAXP6AXKGEHHHH@Z@Z");
IMP void keyboardHandlerUnregister(Handler) SHV("?keyboardHandlerUnregister@@YAXP6AXKGEHHHH@Z@Z");
IMP int createTexture(const char*) SHV("?createTexture@@YAHPEBD@Z");
IMP void drawTexture(int,int,int,int,float,float,float,float,float,float,float,float,float,float,float,float)
    SHV("?drawTexture@@YAXHHHHMMMMMMMMMMMM@Z");
IMP void nativeInit(uint64_t) SHV("?nativeInit@@YAX_K@Z");
IMP void nativePush64(uint64_t) SHV("?nativePush64@@YAX_K@Z");
IMP uint64_t* nativeCall() SHV("?nativeCall@@YAPEA_KXZ");

template<typename T> inline void push(T x) {
    static_assert(sizeof(T)<=8);
    uint64_t word=0;
    memcpy(&word,&x,sizeof(T));
    nativePush64(word);
}
template<typename... T> inline uint64_t call(uint64_t id,T... args) {
    nativeInit(id);
    (push(args),...);
    const uint64_t* result=nativeCall();
    return result?*result:0;
}
inline float aspectRatio() {
    uint64_t raw=call(0xF1307EF624A80D87ULL,0);
    float ratio=0;
    memcpy(&ratio,&raw,4);
    return (ratio>=1.0f && ratio<=6.0f)?ratio:16.f/9.f;
}
