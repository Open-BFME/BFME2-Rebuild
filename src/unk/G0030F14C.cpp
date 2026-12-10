// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0030F14C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// The drawable-list callback follows the shape of Zero Hour's addDrawableToList (SelectionInfo.cpp).
#include "Common/LoneRealField.h"
#include "Common/Player.h"
#include "Common/PlayerList.h"
#include "Common/ThingTemplate.h"
#include "GameClient/Drawable.h"
#include "GameClient/PriorityPickDrawable.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"

// Model condition 73 (ACTIVELY_CONSTRUCTING in the model-condition name table).
static const ModelConditionFlagType MODELCONDITION_ACTIVELY_CONSTRUCTING = (ModelConditionFlagType)73;

// FUNCTION: BFME2 0x0030F14C size=351 name=?Rva0030F14CSelect@@YAHPAVDrawable@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int addDrawableToPriorityList(Drawable *draw, PriorityPickDrawableStruct *pick)
{
	if (!pick->drawableListToFill)
		return PRIORITYPICK_REJECTED;

	const ThingTemplate *drawTemplate = draw->getTemplate();
	if (!pick->kindsToMatch.test(&drawTemplate->m_kindof))
		return PRIORITYPICK_REJECTED;
	if (pick->kindsToExclude.test(&drawTemplate->m_kindof))
		return PRIORITYPICK_REJECTED;

	Object *obj = draw->getObject();
	if (pick->skipBuildingDozers && obj
			&& obj->testModelConditionState(MODELCONDITION_ACTIVELY_CONSTRUCTING)
			&& obj->isKindOf(KINDOF_DOZER))
		return PRIORITYPICK_REJECTED;

	// Only the low byte of the answer is tested here.
	const char selectable = draw->isSelectable();
	if (!selectable)
		return PRIORITYPICK_REJECTED;

	Bool cleared = false;
	if (obj)
	{
		Player *localPlayer = ThePlayerList->getLocalPlayer();
		if (localPlayer && obj->getShroudStatusForPlayer(localPlayer->getPlayerIndex()) > CELLSHROUD_SHROUDED)
			return PRIORITYPICK_REJECTED;

		if (draw->m_unk0x164 == 5)
			return PRIORITYPICK_REJECTED;

		Object *container = obj->rva002931F5(false);
		if (container && container != obj)
		{
			Drawable *containerDraw = container->getDrawable();
			if (containerDraw && containerDraw->m_unk0x164 == 5)
				return PRIORITYPICK_REJECTED;
		}

		if (obj->getProducerID() != INVALID_ID)
		{
			Object *producer = TheGameLogic->findObjectByID(obj->getProducerID());
			if (producer && producer->isKindOf(KINDOF_HORDE))
			{
				if (producer->testStatus(OBJECT_STATUS_UNSELECTABLE))
					return PRIORITYPICK_REJECTED;
				obj = producer;
				draw = producer->getDrawable();
			}
		}

		const ThingTemplate *objTemplate = obj->getTemplate();
		Int priority;
		if (!objTemplate)
			priority = -1;
		else
		{
			priority = objTemplate->m_selectionPriority;
			if (priority < -1)
				return PRIORITYPICK_REJECTED;
		}
		if (priority > pick->highestPriority)
		{
			pick->drawableListToFill->clear();
			pick->highestPriority = priority;
			cleared = true;
		}
	}

	pick->drawableListToFill->push_back(draw);
	return cleared ? PRIORITYPICK_ADDED_AFTER_CLEARING : PRIORITYPICK_ADDED;
}

// FUNCTION: BFME2 0x0030F2AB size=15 name=?initialize@Rva0030F2ABFields@@QAEPAV1@M@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
LoneRealField *LoneRealField::initialize(Real value)
{
	m_value = value;
	return this;
}

// FUNCTION: BFME2 0x0030F2BA size=13 name=?set@Rva0030F2BAFloatField@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LoneRealField::set(Real value)
{
	m_value = value;
}
