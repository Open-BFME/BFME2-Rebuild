// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00437F61 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/InGameUI.h"
#include "GameNetwork/GameSpy/GameSpyInfo.h"

// FUNCTION: BFME2 0x00437F61 size=82 name=_Rva00437F61 evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00437FB3 size=120 name=?Show@AptMessageBox@@SAXHABVUnicodeString@@0UTreeHintRef00217D4C@@1@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0043802B size=88 name=?Change@AptMessageBox@@SA_NHABVUnicodeString@@0UTreeHintRef00217D4C@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00438083 size=172 name=_Rva00438083 evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0043812F size=7 name=?get@Rva0043812FDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
VideoBuffer *InGameUI::cameoVideoBuffer()
{
	return m_cameoVideoBuffer;
}

// FUNCTION: BFME2 0x00438136 size=7 name=?get@Rva00438136DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0043813D size=7 name=?get@GameSpyInfo@@UBEHXZ evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
UnsignedInt GameSpyInfo::getInternalIP()
{
	return m_localIP;
}
