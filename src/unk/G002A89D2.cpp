// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002A89D2 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "Common/INI.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/Object.h"
#include "GameLogic/CombatChainEntry.h"
#include "GameLogic/SkirmishAI/SkirmishAIManager.h"

extern const FieldParse SkirmishAIDataFieldParseTable[];
extern const FieldParse SkirmishAIDataFields[];

// FUNCTION: BFME2 0x002A89D2 size=61 name=?Rva002A89D2_ParseDifficultyTuning@INI@@SAXPAV1@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002A8A0F size=6 name=?Rva002A8A0FGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const FieldParse *getSkirmishAIDataFields()
{
	return SkirmishAIDataFields;
}

// FUNCTION: BFME2 0x002A8A31 size=24 name=?parseSkirmishAIDataDefinition@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

void parseSkirmishAIDataDefinition(INI *ini)
{
	ini->initFromINI(&TheSkirmishAIManager->m_unk0x010, SkirmishAIDataFieldParseTable);
}

// FUNCTION: BFME2 0x002A8A81 size=48 name=?rva002A8A81@Rva002A8A81@@QAEMPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float CombatChainEntry::getPriorityForObject(const Object *object)
{
	Int chain = object->getTemplate()->getThreatBreakdown();
	for (Int i = 0; i < 16; ++i)
	{
		if (chain == m_slotsA[i])
			return m_slotsB[i];
	}
	return 0.0f;
}
