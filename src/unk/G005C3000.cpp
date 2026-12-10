// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005C3000 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Object.h"
#include "GameLogic/ExperienceTracker.h"
#include "GameLogic/ExperienceLevelStore.h"

// FUNCTION: BFME2 0x005C3000 size=384 name=?ComputeObjectRankValues@@YA_NABVObject@@AAHAAM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C3180 size=85 name=?ComputeObjectRank@@YAHPBVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Int ComputeObjectRank(const Object *object)
{
	ExperienceLevelHandle handle = object->getExperienceTracker()->getCurrentLevelHandle();
	if (!TheExperienceLevelStore->IsValid(handle))
		return 0;
	return TheExperienceLevelStore->GetLevelRank(handle);
}
