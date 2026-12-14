// platformsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0000111F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "ATL/Exception.h"

// FUNCTION: BFME2 0x0000111F size=6 name=?_AtlGetConversionACP@ATL@@YGIXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UINT WINAPI ATL::_AtlGetConversionACP() throw()
{
    return g_pfnGetThreadACP();
}
// FUNCTION: BFME2 0x00001125 size=23 name=?AtlThrow@ATL@@YGXJ@Z evidence=L:vendored=atl-7.1 tier=B hypothesis:mm1-gap-unit
void WINAPI ATL::AtlThrow(HRESULT result)
{
    throw CAtlException(result);
}
// FUNCTION: BFME2 0x0000113D size=26 name=?AtlThrowLastWin32@ATL@@YGXXZ evidence=L:vendored=atl-7.1 tier=B hypothesis:mm1-gap-unit
void WINAPI ATL::AtlThrowLastWin32()
{
    const DWORD error = ::GetLastError();
    AtlThrow(HRESULT_FROM_WIN32(error));
}
// FUNCTION: BFME2 0x0000117D size=6 name=?rva0000117D@@YAKK@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned long rva0000117D(unsigned long value)
{
	return static_cast<unsigned char>(static_cast<unsigned short>(value) >> 8);
}
// FUNCTION: BFME2 0x00001183 size=11 name=?rva00001183@@YAKK@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned long rva00001183(unsigned long value)
{
	return (value >> 16) & 1;
}
// FUNCTION: BFME2 0x0000118E size=11 name=?rva0000118E@@YAKK@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned long rva0000118E(unsigned long value)
{
	return (value >> 18) & 1;
}
// FUNCTION: BFME2 0x000011A2 size=18 name=?SetStatus@Image@Gdiplus@@IBE?AW4Status@2@W432@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
