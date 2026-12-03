// ExperienceLevelStore.h: the table of experience levels consulted by every ExperienceTracker.
//
// Only the lookups the tracker needs are declared; the store's bodies live in
// ExperienceLevelSystem.cpp.
#pragma once
#ifndef BFME2_EXPERIENCELEVELSTORE_H
#define BFME2_EXPERIENCELEVELSTORE_H

#include "Common/GameType.h"

class ExperienceTracker;
class ExperienceLevelList;
class ExperienceLevel;
struct ExperienceLevelNode;

// A position in the store: the list a level belongs to and the node inside it.
struct ExperienceLevelHandle
{
	ExperienceLevelList *m_list;
	ExperienceLevelNode *m_node;
};

class ExperienceLevelStore
{
public:
	ExperienceLevelHandle FindCurrentLevel(const ExperienceTracker *tracker) const;
	// Whether the tracker has not yet earned the experience its current level requires.
	Bool NeedsMoreExperience(const ExperienceTracker *tracker) const;
	// Experience the tracker still lacks for the given level.
	Int ExperienceShortfall(const ExperienceTracker *tracker, Int level, Int *outValue) const;
	// Experience left before the tracker reaches its next level; reports that level's value through outValue when given.
	Int ExperienceUntilNextLevel(const ExperienceTracker *tracker, Int *outValue);
};

extern ExperienceLevelStore *TheExperienceLevelStore;

#endif
