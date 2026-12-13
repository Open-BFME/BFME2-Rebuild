// AITeamBuilder.h: the skirmish AI's team recruiter, embedded in AIBuilder at +0x90. Only the members recovered so far
// are declared; the data layout is not typed yet.
#pragma once
#ifndef BFME2_AITEAMBUILDER_H
#define BFME2_AITEAMBUILDER_H

#include "Common/GameType.h"

class Team;

class AITeamBuilder
{
public:
	Int getCurNumUnits(Team *team);	// counts the team members that can attack or are heroes
};

#endif
