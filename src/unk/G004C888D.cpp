// cl: /O1
#include "GameLogic/Module/HordeDispatchSpecialPowerModuleData.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "GameLogic/Module/SpecialPowerModuleData.h"
#include "GameLogic/Module/CombineHordeSpecialPower.h"
#include "GameLogic/Module/CombineHordeSpecialPowerModuleData.h"
#include "GameLogic/Module/HordeContainInterface.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/PartitionManager.h"
#include "GameLogic/PartitionFilterSameMapStatus.h"
#include "GameLogic/PartitionFilterAlive.h"
#include "GameLogic/PartitionFilterPlayer.h"
#include "GameLogic/Rva003959FA.h"
#include "Common/KindOf.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004C888D name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004C888D size=318 name=?doSpecialPower@CombineHordeSpecialPower@@UAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void CombineHordeSpecialPower::doSpecialPower(unsigned int commandOptions)
{
	Object *object = getObject();
	if (object->isDisabled())
		return;

	startPowerRecharge(1.0f);

	KindOfMaskType hordeMask;
	hordeMask.set(KINDOF_HORDE);
	ObjectIterator iter = ThePartitionManager->iterateObjectsInRange(object->getPosition(),
		getCombineHordeSpecialPowerModuleData()->m_scanRange, 0,
		&PartitionFilterPlayer(object->getControllingPlayer(), true).And(
			PartitionFilterAlive().And(
				Rva003959FA(hordeMask).And(
					PartitionFilterSameMapStatus(object)))), 1);

	for (Object *other = iter.next(); other; other = iter.next())
	{
		HordeContainInterface *horde = other->rva0028C197();
		if (horde && horde->rva0046EA94(object))
		{
			object->getAI()->rva0036EC1D(other, CMD_FROM_AI);
			break;
		}
	}
}

static const FieldParse s_hordeDispatchSpecialPowerParseFieldParse[] =
{
	{ 0, 0, 0, 0 }
};

// FUNCTION: BFME2 0x004C89CB size=27 name=?HordeDispatchSpecialPowerParse_25287D@@YAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void HordeDispatchSpecialPowerParse_25287D(MultiIniFieldParse &parse)
{
	SpecialPowerModuleData::buildFieldParse(parse);
	parse.add(s_hordeDispatchSpecialPowerParseFieldParse, 0);
}

