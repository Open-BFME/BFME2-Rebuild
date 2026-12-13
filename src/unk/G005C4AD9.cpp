// cl: /O1
#include "GameClient/GameWindow.h"
#include "GameClient/WinInstanceData.h"
#include "GameNetwork/GameSpy/GameSpyInfo.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005C4AD9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005C4AD9 size=4 name=?get@Rva005C4AD9LeaField@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const AsciiString &GameSpyInfo::getPingString()
{
	return m_pingString;
}
// FUNCTION: BFME2 0x005C4ADD size=4 name=?get@Rva005C4ADDFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4AE9 size=4 name=?winGetWindowId@GameWindow@@QAEHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int GameWindow::winGetWindowId()
{
	return m_instData.m_id;
}
// FUNCTION: BFME2 0x005C4AED size=4 name=?get@GameWindow@@QBEHXZ evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
int GameWindow::get() const
{
	return m_instData.m_state;
}
// FUNCTION: BFME2 0x005C4B01 size=4 name=?get@Rva005C4B01FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4B05 size=11 name=?Rva005C4B05OrBits@@YAXPAII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void setFlagBits(unsigned int *flags, unsigned int bits)
{
	*flags |= bits;
}
// FUNCTION: BFME2 0x005C4B10 size=11 name=?Rva005C4B10AndInto@@YAXPAII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void maskFlagBits(unsigned int *flags, unsigned int mask)
{
	*flags &= mask;
}
// FUNCTION: BFME2 0x005C4B26 size=48 name=?rva005C4B26@Rva005C41C9@@QAEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4B56 size=64 name=?rva005C4B56@Rva005C4B56@@QAEXHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4B96 size=50 name=?rva005C4B96@Rva005C4B56@@UAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4BC8 size=161 name=?rva005C4BC8@Rva005C4B56@@QAEX_N0H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4C69 size=44 name=?rva005C4C69@Rva005C4B56@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4C95 size=44 name=?rva005C4C95@Rva005C4B56@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4CC1 size=19 name=?rva005C4CC1@Rva005C4B56@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4CD4 size=19 name=?rva005C4CD4@Rva005C4B56@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4CE7 size=52 name=?rva005C4CE7@Rva005C4CE7@@UAEX_NH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C4D1B size=20 name=?rva005C4D1B@Rva005C4D1B@@QAEXABH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
