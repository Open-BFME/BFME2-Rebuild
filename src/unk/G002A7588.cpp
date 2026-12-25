// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002A7588 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Command.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/Object.h"

// FUNCTION: BFME2 0x002A7588 size=48 name=?rva002A7588@Rva002A7588@@QAEHPAURva002A7588In@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int __stdcall getObjectCommandPoints(Object *obj)
{
	if (!obj)
		return 0;
	if (!obj->isKindOf(KINDOF_SELECTABLE))
		return 0;
	if (obj->isKindOf(KINDOF_STRUCTURE))
		return 0;
	if (obj->isKindOf(KINDOF_HORDE))
		return 0;

	return obj->getTemplate()->m_commandPoints;
}

// FUNCTION: BFME2 0x002A75B8 size=17 name=?rva002A75B8@Rva002A75B8@@QAEHPAURva002A7588In@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Command::addObjectPointsInUse(Object *obj)
{
	m_pointsInUse += getObjectCommandPoints(obj);
}

// FUNCTION: BFME2 0x002A75C9 size=17 name=?rva002A75C9@Rva002A75C9@@QAEHPAURva002A7588In@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Command::removeObjectPointsInUse(Object *obj)
{
	m_pointsInUse -= getObjectCommandPoints(obj);
}
