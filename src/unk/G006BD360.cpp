// cl: /O2 /G6
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006BD360 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Geometry.h"
#include "Common/INI.h"

// FUNCTION: BFME2 0x006BD360 size=16 name=?parseGeometryRotationAnchorOffset@@YAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseGeometryRotationAnchorOffset(INI *ini, void *instance, void *store, const void *userData)
{
	INI::parseCoord2D(ini, instance, static_cast<char *>(store) + 8, userData);
}
// FUNCTION: BFME2 0x006BD370 size=21 name=?calcDotProduct@@YAMABVCoord3D@@0@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006BD390 size=134 name=?bfmeApplyVNB@GeometryShape@@QAEXPAUBfmeVecVNB@@M@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006BD420 size=45 name=?getValue@Rva0087DBA0Owner@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006BD450 size=17 name=?getMaxHeightBelowPosition@BfmeShape@GeometryInfo@@QBEMXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006BD470 size=26 name=?getLocalCenter@GeometryInfo@@QAEXPAUCoord3DBase@@@Z evidence=X:map request tier=B hypothesis:mm1-gap-unit
void GeometryInfo::getLocalCenter(Coord3DBase *center)
{
	*center = m_center;
}

// FUNCTION: BFME2 0x006BD490 size=25 name=?Rva006BD490DispatchRaw@@YAXPAVRva006BD490Receiver@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006BD4C0 size=7 name=?get@Rva006BD4C0SubDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006BD4D0 size=9 name=?Rva006BD4D0Square@@YANN@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
double Square(double x)
{
	return x * x;
}
