// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003ECA69 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <string.h>
#include "GameLogic/Module/Rva003ECD60Object.h"

// FUNCTION: BFME2 0x003ECA69 size=24 name=?clear@Rva003ECA69Element@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void ThreatInfo::clear()
{
	m_values[0] = 0.0f;
	memset(m_values + 1, 0, sizeof(m_values) - sizeof(m_values[0]));
}
