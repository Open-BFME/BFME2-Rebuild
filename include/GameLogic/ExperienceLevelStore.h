// ExperienceLevelStore.h: the table of experience-level lists (TheExperienceLevelStore).
// Target facts: a level handle is the pair (list, node) passed by value; the getters
// read the level held by the node after following its override chain.
#pragma once
#ifndef BFME2_EXPERIENCELEVELSTORE_H
#define BFME2_EXPERIENCELEVELSTORE_H

#include <list>
#include "Common/GameType.h"
#include "Draft/ExperienceLevel.h"

typedef std::list<ExperienceLevel> ExperienceLevelList;

struct ExperienceLevelHandle
{
	ExperienceLevelList *m_list;
	ExperienceLevelList::iterator m_level;
};

class ExperienceLevelStore
{
public:
	Int GetLevelRank(ExperienceLevelHandle handle) const;				// 0x0028879C
	Int GetRequiredExperience(ExperienceLevelHandle handle) const;		// 0x002887B8
	Int GetExperienceAwardForLevel(ExperienceLevelHandle handle) const;	// 0x002887D1
};

#endif
