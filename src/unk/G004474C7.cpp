// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004474C7 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameNetwork/LANGameInfo.h"
// FUNCTION: BFME2 0x004474C7 size=537 name=?PopulatePlayerTemplateComboBox@@YAXHQAPAVGameWindow@@PAVGameInfo@@_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004476E0 size=7 name=?get@Rva004476E0DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
UnsignedInt LANGameSlot::getLastHeard() const
{
	return m_lastHeard;
}
// FUNCTION: BFME2 0x004476E7 size=40 name=?matchesPeerAddress@Rva004476E7@@QBEHPBURva004476E7Peer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool LANGameSlot::isPlayer(const LANPlayer *player) const
{
	return player && m_state == SLOT_PLAYER && player->m_address.Rva00248CBF(&m_address);
}
