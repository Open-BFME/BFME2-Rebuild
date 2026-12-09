// GettingBuiltBehavior.h: the behavior of a structure while it is being built or rebuilt.
// It derives from UpdateModule; only the module name key is declared so far.
#pragma once
#ifndef BFME2_GETTING_BUILT_BEHAVIOR_H
#define BFME2_GETTING_BUILT_BEHAVIOR_H

#include "Common/GameType.h"
#include "GameLogic/Module/UpdateModule.h"

class GettingBuiltBehavior : public UpdateModule
{
public:
	virtual NameKeyType getModuleNameKey() const;
};

#endif
