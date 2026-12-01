// LivingWorldAIArmyMover.h: the Living World AI's army mover (LivingWorldAIArmyMover.cpp).
// Target facts: the mover's methods take a vector of 20-byte army orders; the order
// search compares each order's first field with the army it is given and reads no
// other field.
#pragma once
#ifndef BFME2_LIVINGWORLDAIARMYMOVER_H
#define BFME2_LIVINGWORLDAIARMYMOVER_H

#include <vector>
#include "Common/GameType.h"

struct BfmePod20	// the map's name for the 20-byte army order type
{
	Int army;
	Int details[4];	// not read by the order search
};

typedef char BfmePod20Size[(sizeof(BfmePod20) == 0x14) ? 1 : -1];

class LivingWorldAIArmyMover
{
public:
	Bool isArmyOrdered(_STL::vector<BfmePod20> *orders, Int player, Int army);
};

#endif // BFME2_LIVINGWORLDAIARMYMOVER_H
