// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005BFD35 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/Rva005C1A85Owner.h"
#include "GameClient/StatsReportTarget.h"

// FUNCTION: BFME2 0x005BFD35 size=2297 name=?ProcessStrategicSinglePlayerGame@StatsReporter@@SAXPAVLivingWorldPlayer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C062E size=4658 name=?ProcessOnlineGameResults@StatsReporter@@SAXPAVPlayer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C1A85 size=8 name=?rva005C1A85@Rva005C1A85Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva005C1A85Owner::rva005C1A85()
{
	m_target->flush();
}
