// Per-player build manager. registerBuildable appends to the pending vector
// or active list according to the buildable's state.
#pragma once
#ifndef BFME2_AIBUILDER_H
#define BFME2_AIBUILDER_H

#include <stddef.h>
#include <list>
#include <vector>
#include "Common/GameType.h"

class AIBuildable;
class Coord3D;
class Object;
class Player;
class TeamPrototype;
class Xfer;

extern template void std::vector<AIBuildable *>::push_back(AIBuildable *const &);
extern template void std::list<AIBuildable *>::push_back(AIBuildable *const &);

class AIBuilder
{
public:
	AIBuilder(Player *player);
	~AIBuilder();

	void update();
	void onUnitCreated(Object *factory, Object *unit, Bool isHorde);
	void registerProducedObject(Object *object);	// files a newly owned object under the builders that track its kind
	void registerBuildable(AIBuildable *buildable);
	void unRegisterProducedObject(Object *object);
	void unRegisterBuildable(AIBuildable *buildable);
	void rva004EC072(TeamPrototype *team);	// forwards to the team builder at +0x90
	void rva004EC07D(TeamPrototype *team);	// forwards to the team builder at +0x90
	void rva004EC2D4(ObjectID objectID);	// dozer completion
	Coord3D getBasePosition();				// 0x004EBF4B: the base builder's position, zero when it has none

	unsigned char m_unk0x00[0x130];
	std::vector<AIBuildable *> m_pendingBuildables;
	std::list<AIBuildable *> m_activeBuildables;
	unsigned char m_unrecoveredTail[0x1C];
};
typedef char AIBuilderSize[(sizeof(AIBuilder) == 0x15C) ? 1 : -1];
typedef char AIBuilderPendingBuildablesOffset[(offsetof(AIBuilder, m_pendingBuildables) == 0x130) ? 1 : -1];
typedef char AIBuilderActiveBuildablesOffset[(offsetof(AIBuilder, m_activeBuildables) == 0x13C) ? 1 : -1];

#endif
