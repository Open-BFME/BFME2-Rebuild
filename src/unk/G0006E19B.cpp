// dxsdk
#include "GameClient/W3DTerrainTracks.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0006E19B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0006E19B size=6 name=?Rva0006E19BGetByte@@YAEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "WW3D2/dxwrapper.h"

bool isTriangleDrawEnabled()
{
	return DXWrapper::_Is_Triangle_Draw_Enabled();
}

// FUNCTION: BFME2 0x0006E1A1 size=6 name=?Rva0006E1A1GetByte@@YAEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned char Rva0006E1A1GetByte()
{
	return bfmeCameraProjectionOverride;
}
// FUNCTION: BFME2 0x0006E1A7 size=25 name=?bfmeGoELHb@@YAXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
