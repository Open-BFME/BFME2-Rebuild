// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004483BC name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameNetwork/LANGameInfo.h"

// FUNCTION: BFME2 0x004483BC size=103 name=?getSlotNum@Rva004482FB@@QAEHVUnicodeString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int LANGameInfo::getSlotNum(UnicodeString userName)
{
	if (!m_inGame)
		return -1;

	for (Int i = 0; i < MAX_SLOTS; ++i)
	{
		const LANGameSlot *slot = getLANSlot(i);
		if (slot->isPlayer(userName))
			return i;
	}
	return -1;
}
