// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004EC83F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/SkirmishAI/AIBuilder.h"
#include "GameLogic/SkirmishAI/AIBuildable.h"

// FUNCTION: BFME2 0x004EC83F size=42 name=?registerBuildable@AIBuilder@@QAEXPAVAIBuildable@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AIBuilder::registerBuildable(AIBuildable *buildable)
{
	if (buildable->m_unk0x10 == 0)
		m_pendingBuildables.push_back(buildable);
	else
		m_activeBuildables.push_back(buildable);
}
