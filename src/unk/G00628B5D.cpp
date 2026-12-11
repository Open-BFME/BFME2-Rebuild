// platformsdk
#include "ATL/CImage.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00628B5D name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00628B5D size=71 name=??0CInitGDIPlus@CImage@ATL@@QAE@XZ evidence=L:vendored=atl-7.1 tier=B hypothesis:mm1-gap-unit
ATL::CImage::CInitGDIPlus::CInitGDIPlus() throw()
    : m_dwToken(0), m_nCImageObjects(0)
{
    __try
    {
        InitializeCriticalSection(&m_sect);
    }
    __except (EXCEPTION_EXECUTE_HANDLER)
    {
        ATL::_AtlRaiseException(EXCEPTION_ACCESS_VIOLATION);
    }
}

// FUNCTION: BFME2 0x00628BA4 size=20 name=??1CInitGDIPlus@CImage@ATL@@QAE@XZ evidence=L:vendored=atl-7.1 tier=B hypothesis:mm1-gap-unit
ATL::CImage::CInitGDIPlus::~CInitGDIPlus() throw()
{
    ReleaseGDIPlus();
    DeleteCriticalSection(&m_sect);
}
