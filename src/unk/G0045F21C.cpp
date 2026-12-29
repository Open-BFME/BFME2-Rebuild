// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0045F21C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/StancesBehavior.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/AIUpdate.h"

// FUNCTION: BFME2 0x0045F21C size=25 name=?rva0045F21C@StancesBehavior@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void StancesBehavior::rva0045F21C()
{
	if (m_unk0x30 == 3)
		changeStance(5);
	else if (m_unk0x30 == 4)
		changeStance(1);
}

// FUNCTION: BFME2 0x0045F235 size=91 name=?rva0045F235@StancesBehavior@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void StancesBehavior::rva0045F235()
{
	if (m_unk0x30 == 5)
		changeStance(3);

	Int stance = m_unk0x30;
	if (stance == 3 || stance == 1 || stance == 4)
	{
		Object *obj = getObject();
		if (obj != NULL && !obj->testStatus(OBJECT_STATUS_HIDDEN))
		{
			AIUpdateInterface *ai = obj->getAI();
			if (ai != NULL)
				ai->startGuardingHere(stance == 3 || stance == 4);
		}
	}
}
// FUNCTION: BFME2 0x0045F290 size=49 name=?update@StancesBehavior@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime StancesBehavior::update()
{
	Object *obj = getObject();
	if (obj != NULL && obj->testStatus(OBJECT_STATUS_IS_LEAVING_FACTORY))
		return UPDATE_SLEEP_NONE;

	if (m_unk0x30 == 0)
		changeStance(1);

	return UPDATE_SLEEP_FOREVER;
}
// FUNCTION: BFME2 0x0045F2C1 size=20 name=?assign@Rva0045F2C1@@QAEXPBURva0045F2C1Record@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
