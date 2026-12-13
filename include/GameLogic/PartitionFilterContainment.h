#pragma once

#include "Common/GameType.h"

class Object;

// Shared state for checking the occupants of a potential garrison.
struct GarrisonRelationshipCheck
{
	const Object *object;
	Bool hasEnemy;
};
