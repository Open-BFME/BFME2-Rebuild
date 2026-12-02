// cl: /O1
// stlport46
#include "Common/INI.h"
#include "GameLogic/Module/StopSpecialPowerModuleData.h"
#include "GameLogic/Module/SpecialPowerModule.h"
#include "GameLogic/Module/SiegeDeployHordeSpecialPower.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004C64EE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004C64EE size=154 name=?update@SiegeDeployHordeSpecialPower@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime SiegeDeployHordeSpecialPower::update()
{
	Object *target = TheGameLogic->findObjectByID(m_unk0x38);
	AIUpdateInterface *ai = getObject()->getAI();
	if (ai != NULL && ai->vslot143() != CMD_FROM_PLAYER)
	{
		if (target != NULL && !target->isEffectivelyDead())
		{
			if (target->testStatus(OBJECT_STATUS_DEPLOYED))
			{
				if (++m_unk0x48 >= BfmeLogicFramesPerSecond)
				{
					m_unk0x48 = 0;
					ai->aiIdle(CMD_FROM_AI);
					ai->aiMoveToPosition(&m_unk0x3C, CMD_FROM_AI);
					return UPDATE_SLEEP_FOREVER;
				}
			}
			else
			{
				ai->aiMoveToObject(target, CMD_FROM_AI);
			}
			return UPDATE_SLEEP_NONE;
		}
		ai->aiIdle(CMD_FROM_AI);
	}
	return UPDATE_SLEEP_FOREVER;
}
// FUNCTION: BFME2 0x004C6588 size=457 name=?initiateIntentToDoSpecialPower@SiegeDeployHordeSpecialPower@@UAEXPBVSpecialPowerTemplate@@PBVObject@@PBVCoord3D@@IPBVWaypoint@@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// Field parse table for StopSpecialPowerModuleData (decoded from retail image).
static const FieldParse s_stopSpecialPowerModuleDataFieldParse[] =
{
	{ "StopPowerTemplate", INI::parseSpecialPowerTemplate, 0, 0x7C },
	{ 0, 0, 0, 0 }
};

// FUNCTION: BFME2 0x004C6751 size=27 name=?buildFieldParse@StopSpecialPowerModuleData@@SAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void StopSpecialPowerModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	SpecialPowerModuleData::buildFieldParse(parse);
	parse.add(s_stopSpecialPowerModuleDataFieldParse, 0);
}

