// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004F597F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/MissionStats.h"

// FUNCTION: BFME2 0x004F597F size=31 name=?rva004F597F@MissionStats@@QAEXXZ evidence=X:proven (snapshot-name|vtable-slot) tier=B hypothesis:mm1-gap-unit
void MissionStats::rva004F597F()
{
	for (Int i = 0; i < MISSION_STATS_PLAYER_COUNT; ++i)
	{
		m_unitsKilled[i] = 0;
		m_buildingsKilled[i] = 0;
	}
	m_unitsLost = 0;
	m_buildingsLost = 0;
}
