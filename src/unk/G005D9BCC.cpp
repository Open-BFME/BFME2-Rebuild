// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D9BCC name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005D9BCC size=142 name=?shouldActivate@AISpecialPowerToggleMounted@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "Common/Player.h"
#include "Common/Team.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/AISpecialPowerToggleMounted.h"
#include "GameLogic/Object.h"

// Counts the team's members that are not carried by a rider-kind container and fires when the
// side opposite the source's current state is the larger one. Never fires for the default team.
bool AISpecialPowerToggleMounted::shouldActivate(Object *source)
{
	Team *team = source->getTeam();
	if (team != source->getControllingPlayer()->getDefaultTeam())
	{
		int mounted = 0;
		int dismounted = 0;
		for (DLINK_ITERATOR<Object> iter = team->iterate_TeamMemberList(); !iter.done(); iter.advance())
		{
			Object *member = iter.cur();
			if (member->getContainedBy() && member->getContainedBy()->getTemplate()->isKindOf0x115())
				continue;
			if (member->getTemplate()->getThreatBreakdown() == 3)
				++mounted;
			else
				++dismounted;
		}
		if (!source->testModelConditionState((ModelConditionFlagType)0xD6))
			return mounted > dismounted;
		return dismounted > mounted;
	}
	return false;
}
