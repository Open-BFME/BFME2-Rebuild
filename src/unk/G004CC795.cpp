// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004CC795 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/TemporarilyDefectUpdate.h"
#include "GameLogic/Module/TemporarilyDefectUpdateModuleData.h"
#include "GameLogic/Object.h"
#include "GameLogic/GameLogic.h"
#include "Common/ThingTemplate.h"

// FUNCTION: BFME2 0x004CC795 size=148 name=?defectNow@TemporarilyDefectUpdate@@QAEXPAVObject@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void TemporarilyDefectUpdate::defectNow(Object *defectTo, UnsignedInt endFrame)
{
	if (m_unk0x20 != 0)
		return;
	if (defectTo == NULL || getObject() == NULL)
		return;
	if (getObject()->testStatus(OBJECT_STATUS_TEMPORARILY_DEFECTED))
		return;

	const TemporarilyDefectUpdateModuleData *data = static_cast<const TemporarilyDefectUpdateModuleData *>(m_moduleData);
	m_unk0x28 = defectTo->getID();
	getObject()->rva00298AAD(defectTo->getTeam());
	if (defectTo->getTemplate()->isKindOf(KINDOF_SPELL_BOOK))
	{
		setWakeFrame(getObject(), UPDATE_SLEEP_FOREVER);
		return;
	}

	m_unk0x24 = TheGameLogic->getFrame();
	if (endFrame > 0)
		m_unk0x20 = endFrame;
	else
		m_unk0x20 = data->m_defectDuration + m_unk0x24;
	setWakeFrame(getObject(), (UpdateSleepTime)(BfmeLogicFramesPerSecond * 2));
	m_unk0x2C = FALSE;
}
