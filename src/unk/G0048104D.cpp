// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0048104D name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "GameLogic/Module/SlaughterHordeContainModuleData.h"
#include "GameLogic/Module/CitadelSlaughterHordeContainModuleData.h"

extern KindOfMaskType KINDOFMASK_NONE;

// FUNCTION: BFME2 0x0048104D size=136 name=??0SlaughterHordeContainModuleData@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
SlaughterHordeContainModuleData::SlaughterHordeContainModuleData()
	: m_cashBackPercent(0.5f)
{
	m_canAlwaysEnter.initFromStorages(KINDOFMASK_NONE, KINDOFMASK_NONE);
}

// FUNCTION: BFME2 0x004810D5 size=62 name=??1SlaughterHordeContainModuleData@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
SlaughterHordeContainModuleData::~SlaughterHordeContainModuleData()
{
}

// FUNCTION: BFME2 0x0048112F size=155 name=??0CitadelSlaughterHordeContainModuleData@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
CitadelSlaughterHordeContainModuleData::CitadelSlaughterHordeContainModuleData()
	: m_fxForRingEntry(0)
{
	m_statusForRingEntry.clear();
	m_objectToDestroyForRingEntry.initFromStorages(KINDOFMASK_NONE, KINDOFMASK_NONE);
}
