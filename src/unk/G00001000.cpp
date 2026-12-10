// platformsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00001000 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00001000 size=7 name=?get@Rva00001000DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00001007 size=13 name=?set@Rva00001007ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00001020 size=89 name=?_AtlVerifyStackAvailable@_ATL_SAFE_ALLOCA_IMPL@ATL@@YA_NI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include <windows.h>
#include <malloc.h>

namespace ATL {
namespace _ATL_SAFE_ALLOCA_IMPL {

bool _AtlVerifyStackAvailable(size_t Size)
{
    bool bStackAvailable = true;

    __try
    {
        PVOID p = _alloca(Size + 0x2000);
        (p);
    }
    __except ((EXCEPTION_STACK_OVERFLOW == GetExceptionCode()) ?
                   EXCEPTION_EXECUTE_HANDLER :
                   EXCEPTION_CONTINUE_SEARCH)
    {
        bStackAvailable = false;
        _resetstkoflw();
    }
    return bStackAvailable;
}

}
}
