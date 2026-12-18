#include "GameNetwork/GameSpy/GameSpyInfo.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00091A25 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00091A25 size=4 name=?get@Rva00091A25LeaField@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
StagingRoomMap *GameSpyInfo::getStagingRoomList()
{
	return &m_stagingRooms;
}

// FUNCTION: BFME2 0x00091A29 size=9 name=?get@Rva00091A29ShrAndField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00091A32 size=10 name=?get@Rva00091A32Shr3AndField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00091A3C size=8 name=?Rva00091A3CGetFirstMapObject@@YAPAVMapObject@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "Common/MapObject.h"

MapObject *Rva00091A3CGetFirstMapObject()
{
	return MapObject::getFirstMapObject();
}

// FUNCTION: BFME2 0x00091A44 size=4 name=?get@Rva00091A44FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00091A48 size=7 name=?get@Rva00091A48FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00091A4F size=7 name=?get@Rva00091A4FFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
