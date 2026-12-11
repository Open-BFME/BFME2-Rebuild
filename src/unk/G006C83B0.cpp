// cl: /O2
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006C83B0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "profile/ProfileFuncLevel.h"

// FUNCTION: BFME2 0x006C83B0 size=958 name=?rva006C83B0@@YAXAAVDebug@@IPBQBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006C8780 size=7 name=?GetCalls@Id@ProfileFuncLevel@@QBE_KI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned __int64 ProfileFuncLevel::Id::GetCalls(unsigned int frame) const
{
	return 0;
}

// FUNCTION: BFME2 0x006C8790 size=5 name=?EnumProfile@Thread@ProfileFuncLevel@@QBE_NIAAVId@2@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool ProfileFuncLevel::Thread::EnumProfile(unsigned int index, Id &id) const
{
	return false;
}

// FUNCTION: BFME2 0x006C87A0 size=13 name=?GetCaller@Id@ProfileFuncLevel@@QBE?AVIdList@2@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
ProfileFuncLevel::IdList ProfileFuncLevel::Id::GetCaller(unsigned int) const
{
	return IdList();
}

// FUNCTION: BFME2 0x006C9630 size=12 name=?store@Rva006C9630DwordSlot@@QAEII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
