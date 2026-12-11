#pragma once

#include <windows.h>

namespace ATL {

inline __declspec(noreturn) void _AtlRaiseException(
    DWORD exceptionCode, DWORD exceptionFlags = EXCEPTION_NONCONTINUABLE)
{
    RaiseException(exceptionCode, exceptionFlags, 0, NULL);
}

class CImage {
private:
    class CInitGDIPlus {
    public:
        CInitGDIPlus() throw();
        ~CInitGDIPlus() throw();
        void ReleaseGDIPlus() throw();

    private:
        ULONG_PTR m_dwToken;
        CRITICAL_SECTION m_sect;
        LONG m_nCImageObjects;
    };

public:
    virtual ~CImage() throw();
};

}
