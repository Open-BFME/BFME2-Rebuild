// TerrainResourceClientBehavior.h: a client behavior that shows the in-game UI's resource selection
// feedback while its flag is set. SIZE 0x10 (ModuleFactory operator new).
// The constructor calls ClientBehaviorModule's, stores its own table at +0x0 and clears the flag.
#pragma once
#ifndef BFME2_TERRAIN_RESOURCE_CLIENT_BEHAVIOR_H
#define BFME2_TERRAIN_RESOURCE_CLIENT_BEHAVIOR_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ClientBehaviorModule.h"

class Thing;
class ModuleData;

class TerrainResourceClientBehavior : public ClientBehaviorModule
{
public:
	TerrainResourceClientBehavior(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	const char *name() const;

private:
	Bool m_feedbackShown;	// +0x0C set by createSelectionFeedback, cleared by removeSelectionFeedback
};
// SIZE 0x10
typedef char TerrainResourceClientBehavior_size[(sizeof(TerrainResourceClientBehavior) == 0x10) ? 1 : -1];

#endif
