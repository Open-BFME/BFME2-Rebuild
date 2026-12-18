#include "Common/Overridable.h"

// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00248CBF name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameNetwork/LANGameInfo.h"

extern int g_Va00E0333C;

// FUNCTION: BFME2 0x00248CBF size=30 name=?Rva00248CBF@BfmeNetAddress@@QBE_NPBU1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool BfmeNetAddress::Rva00248CBF(const BfmeNetAddress *other) const
{
	return m_ip == other->m_ip && m_port == other->m_port;
}
// FUNCTION: BFME2 0x00248CDD size=30 name=?rva00248CDD@Rva00248CDD@@QBE_NABV1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00248CFB size=13 name=?set@Rva00248CFBByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00248D08 size=5 name=?markAsOverride@Overridable@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (Overridable::*OverridableMarkAsOverride)(void) = &Overridable::markAsOverride;
// FUNCTION: BFME2 0x00248D0D size=7 name=?get@Rva00248D0DByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00248D14 size=13 name=?set@Rva00248D14DwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00248D21 size=20 name=?getSlotAddress@LANGameInfo@@QBEPBUBfmeNetAddress@@H@Z evidence=P:provisional (agent) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00248D35 size=43 name=?rva00248D35@Rva00248D35@@QAEXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00248D60 size=6 name=?Rva00248D60Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00248D60Get()
{
	return g_Va00E0333C;
}

// FUNCTION: BFME2 0x00248D66 size=6 name=?Rva00248D66Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00248D77 size=13 name=?set@Rva00248D77DwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

const BfmeNetAddress *LANGameInfo::getSlotAddress(Int slot) const
{
	return &m_LANSlot[slot].m_address;
}

Bool BfmeNetAddress::Rva00248CDD(const BfmeNetAddress *other) const
{
	return !(m_ip == other->m_ip && m_port == other->m_port);
}

void LANGameInfo::setSlotLastHeard(Int slotNum, UnsignedInt time)
{
	if (m_LANSlot[slotNum].isHuman())
		m_LANSlot[slotNum].m_lastHeard = time;
}
