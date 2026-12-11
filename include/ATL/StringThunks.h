#ifndef ATL_STRINGTHUNKS_H
#define ATL_STRINGTHUNKS_H

#include <windows.h>

namespace ATL
{
typedef int (WINAPI *ATLCOMPARESTRINGW)(LCID, DWORD, LPCWSTR, int, LPCWSTR, int);
typedef BOOL (WINAPI *ATLGETSTRINGTYPEEXW)(LCID, DWORD, LPCWSTR, int, LPWORD);
typedef int (WINAPI *ATLLSTRCMPIW)(LPCWSTR, LPCWSTR);
typedef LPWSTR (WINAPI *ATLCHARLOWERW)(LPWSTR);
typedef LPWSTR (WINAPI *ATLCHARUPPERW)(LPWSTR);
typedef DWORD (WINAPI *ATLGETENVIRONMENTVARIABLEW)(LPCWSTR, LPWSTR, DWORD);

struct _AtlStringThunks
{
    ATLCOMPARESTRINGW pfnCompareStringW;
    ATLGETSTRINGTYPEEXW pfnGetStringTypeExW;
    ATLLSTRCMPIW pfnlstrcmpiW;
    ATLCHARLOWERW pfnCharLowerW;
    ATLCHARUPPERW pfnCharUpperW;
    ATLGETENVIRONMENTVARIABLEW pfnGetEnvironmentVariableW;
};

extern _AtlStringThunks _strthunks;
void _AtlInstallStringThunk(PVOID* thunk, PVOID win9xFunction, PVOID ntFunction) throw();
LPWSTR WINAPI CharLowerWFake(LPWSTR psz);
}

#endif
