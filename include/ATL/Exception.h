#pragma once

#include <windows.h>

namespace ATL
{
class CAtlException
{
public:
    CAtlException(HRESULT result) throw() : m_hr(result) {}

    HRESULT m_hr;
};

typedef UINT (WINAPI *ATLGETTHREADACP)();
extern ATLGETTHREADACP g_pfnGetThreadACP;

UINT WINAPI _AtlGetConversionACP() throw();
__declspec(noreturn) void WINAPI AtlThrow(HRESULT result);
__declspec(noreturn) void WINAPI AtlThrowLastWin32();
}
