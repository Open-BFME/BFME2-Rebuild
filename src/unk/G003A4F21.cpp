// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003A4F21 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/StrafeAreaUpdate.h"
#include "GameLogic/Module/StrafeAreaUpdateModuleData.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/AICommandInterface.h"
#include "GameLogic/Object.h"
#include "GameClient/FXParticleSystem/WindModuleInfo.h"

// FUNCTION: BFME2 0x003A4F21 size=185 name=?rva003A4F21@StrafeAreaUpdate@@QAE_NPBVCoord3D@@0@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
Bool StrafeAreaUpdate::rva003A4F21(const Coord3D *from, const Coord3D *to)
{
	const ModuleData *base = getModuleData();
	const StrafeAreaUpdateModuleData *data = static_cast<const StrafeAreaUpdateModuleData *>(base);
	AIUpdateInterface *ai = getObject()->getAI();
	AIUpdateInterface *aircraft = 0;
	if (ai)
		aircraft = ai->vslot098();
	if (!aircraft)
		return false;

	m_target = *to;
	m_start = *from;
	m_sweepOffset = data->m_initialSweepPhase;
	m_strafeMode = 0;
	m_strafing = false;

	StrafeDirection direction(m_target);
	direction.sub(m_start);
	Real heading = atan2(direction.y, direction.x);
	getObject()->setOrientation(heading);
	aircraft->getAICommandInterface()->aiMoveToPosition(&m_target, (CommandSourceType)2);
	return true;
}

// FUNCTION: BFME2 0x003A4FDA size=948 name=?update@StrafeAreaUpdate@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003A53C4 size=186 name=??0WindModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::WindModuleInfo::WindModuleInfo()
{
	m_windMotion = 1;
	m_reals[0] = DEFAULT_STRENGTH;
	m_reals[1] = DEFAULT_FULL_STRENGTH_DIST;
	m_reals[2] = DEFAULT_ZERO_STRENGTH_DIST;
	m_reals[3] = 0.0f;
	m_reals[4] = DEFAULT_ANGLE_CHANGE;
	m_reals[5] = DEFAULT_ANGLE_CHANGE;
	m_reals[6] = DEFAULT_ANGLE_CHANGE_MAX;
	m_reals[8] = 0.0f;
	m_reals[9] = DEFAULT_MOTION_START_ANGLE_MAX;
	m_reals[7] = DEFAULT_MOTION_START_ANGLE;
	m_reals[11] = DEFAULT_MOTION_END_ANGLE_MIN;
	m_reals[12] = DEFAULT_MOTION_END_ANGLE_MAX;
	m_reals[10] = DEFAULT_MOTION_END_ANGLE;
	m_flag = true;
	m_extraA = 0.0f;
	m_extraB = 0.0f;
}
