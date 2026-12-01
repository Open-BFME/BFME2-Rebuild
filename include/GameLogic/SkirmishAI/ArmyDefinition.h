// ArmyDefinition.h: the lookup the skirmish AI makes in a player's army definition. The ledger has no real name for the
// definition class, so it keeps the placeholder spelling. The lookup compares the string at the start of each member
// entry with the requested unit name and returns the entry, or null. An entry holds one army percentage per skirmish
// phase after that name.
#pragma once
#ifndef BFME2_ARMYDEFINITION_H
#define BFME2_ARMYDEFINITION_H

#include "Common/AsciiString.h"

class ArmyMemberDefinition : public StringBase<char>
{
public:
	float *getPercentageOfArmy(int phase);
};

class Rva0041F449
{
public:
	StringBase<char> *rva0041F449(const StringBase<char> &name);
};

#endif
