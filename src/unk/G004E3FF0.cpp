#include "Common/Rva004E3FF0ByteSlot.h"
#include "GameClient/ObjectivesMenu.h"
#include "GameClient/AptPlayer.h"
#include "GameClient/AptPlayerStatus.h"
#include "GameClient/Shell.h"
extern AptPlayerStatus *g_Va00A04450;
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004E3FF0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004E3FF0 size=10 name=?set@Rva004E3FF0ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva004E3FF0ByteSlot::set(unsigned char value)
{
	m_value = value;
}

// FUNCTION: BFME2 0x004E4007 size=6 name=?GetSnapshotName@ObjectivesMenu@@MBEPBDXZ evidence=X:proven (GetSnapshotName slot 2) tier=B hypothesis:mm1-gap-unit
const char *ObjectivesMenu::GetSnapshotName() const
{
	return "ObjectivesMenu";
}

// FUNCTION: BFME2 0x004E400D size=43 name=?Rva004E400DEnable@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva004E400DEnable(void)
{
	if (g_Va00A04450 == 0)
		return;
	if (g_Va00A04450->m_flag278)
		return;
	g_Va00A04450->m_flag278 = true;
	TheShell->setClearBackground(true);
	g_bfmeAptWindowManager->enable();
}
