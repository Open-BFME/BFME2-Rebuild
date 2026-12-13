// cl: /O1
// stlport46
#include "Common/INI.h"
#include "GameLogic/Module/SpawnUnitBehaviorModuleData.h"
#include "GameLogic/Module/SpawnUnitBehavior.h"
#include "GameLogic/Module/ProductionUpdate.h"
#include "GameLogic/Object.h"
#include "GameLogic/GameLogic.h"
#include "Common/Player.h"
#include "Common/ThingTemplate.h"
#include "Common/ThingFactory.h"
#include "GameClient/ControlBar.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004B8840 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// Field parse table for SpawnUnitBehaviorModuleData (decoded from retail image).
static const FieldParse s_spawnUnitBehaviorModuleDataFieldParse[] =
{
	{ "UnitName", INI::parseAsciiString, 0, 0x8 },
	{ "UnitCommand", INI::parseAsciiString, 0, 0xC },
	{ "SpawnOnce", INI::parseBool, 0, 0x1C },
	{ 0, 0, 0, 0 }
};

// FUNCTION: BFME2 0x004B8840 size=17 name=?buildFieldParse@SpawnUnitBehaviorModuleData@@SAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void SpawnUnitBehaviorModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	parse.add(s_spawnUnitBehaviorModuleDataFieldParse, 0);
}

// FUNCTION: BFME2 0x004B8851 size=30 name=?rva004B8851@SpawnUnitBehavior@@UBE?AVAsciiString@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AsciiString SpawnUnitBehavior::getUnitName() const
{
	const ModuleData *moduleData = getModuleData();
	return static_cast<const SpawnUnitBehaviorModuleData *>(moduleData)->m_unitName;
}

// FUNCTION: BFME2 0x004B886F size=341 name=?update@SpawnUnitBehavior@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime SpawnUnitBehavior::update()
{
	Object *object = getObject();
	const ModuleData *moduleData = getModuleData();
	const SpawnUnitBehaviorModuleData *data = static_cast<const SpawnUnitBehaviorModuleData *>(moduleData);
	Player *player = object->getControllingPlayer();
	if (!player)
		return static_cast<UpdateSleepTime>(BfmeLogicFramesPerSecond);
	if (TheGameLogic->m_frame < BfmeLogicFramesPerSecond)
		return static_cast<UpdateSleepTime>(BfmeLogicFramesPerSecond);
	if (!player->m_unk0x735[0])
		return static_cast<UpdateSleepTime>(BfmeLogicFramesPerSecond);
	if (object->m_modelConditions.testShifted(67) || object->m_modelConditions.testShifted(69))
		return static_cast<UpdateSleepTime>(BfmeLogicFramesPerSecond);

	ProductionUpdateInterface *production = object->getProductionUpdateInterface(false);
	if (production && production->pslot17() > 0u)
	{
		if (production->pslot17() > 1u)
		{
			const ProductionEntry *entry = production->firstProduction();
			const ThingTemplate *queuedUnit = entry->m_unk0x08;
			if (queuedUnit && queuedUnit->getName() == getUnitName())
				production->pslot10(entry->m_unk0x10);
		}
	}
	else
	{
		Command *command = &player->m_command;
		if (command)
		{
			const ThingTemplate *unit = TheThingFactory->findTemplate(data->m_unitName);
			if (unit && command->canAffordCommandPoints(unit, 0))
			{
				const CommandButton *button = TheControlBar->findCommandButton(data->m_unitCommand);
				if (!data->m_spawnOnce || m_unk0x24)
				{
					if (button)
						object->doCommandButton(button, 2, false);
					m_unk0x24 = false;
				}
			}
		}
	}
	return static_cast<UpdateSleepTime>(BfmeLogicFramesPerSecond);
}
