// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00447773 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameNetwork/LANGameInfo.h"

// FUNCTION: BFME2 0x00447773 size=33 name=?getLANSlot@LANGameInfo@@QAEPAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const LANGameSlot *LANGameInfo::getLANSlot(Int slotNum) const
{
	if (slotNum < 0 || slotNum >= 8)
		return NULL;

	return &m_LANSlot[slotNum];
}
