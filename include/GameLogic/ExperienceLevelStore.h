// ExperienceLevelStore.h: the table of experience levels consulted by every ExperienceTracker.
//
// Only the lookups the tracker needs are declared; the store's bodies live in
// ExperienceLevelSystem.cpp.
#pragma once
#ifndef BFME2_EXPERIENCELEVELSTORE_H
#define BFME2_EXPERIENCELEVELSTORE_H

#include "Common/GameType.h"
#include <vector>
#include "Common/AsciiString.h"
#include "GameLogic/ExperienceLevel.h"

class ExperienceTracker;
class ExperienceLevelList;
class ExperienceLevel;
class ExperienceScalarTable;
struct ExperienceLevelNode;

// A position in the store: the list a level belongs to and the node inside it.
struct ExperienceLevelHandle
{
	ExperienceLevelList *m_list;
	ExperienceLevelList::iterator m_node;

	ExperienceLevelHandle() {}
	ExperienceLevelHandle(const ExperienceLevelHandle &other) : m_list(other.m_list), m_node(other.m_node) {}
	ExperienceLevelHandle(ExperienceLevelList *list, ExperienceLevelList::iterator iter) : m_list(list), m_node(iter) {}
	explicit ExperienceLevelHandle(ExperienceLevelList *list) : m_list(list) {}
};

class ExperienceLevelStore
{
public:
	ExperienceLevelHandle FindCurrentLevel(const ExperienceTracker *tracker) const;	// 0x00288D2F
	ExperienceLevelHandle GetNextLevel(ExperienceLevelHandle handle) const;	// 0x00288ABC
	ExperienceScalarTable *FindExperienceScalarTableByName(const AsciiString &name) const;	// 0x00288AF2
	ExperienceLevelList *FindExperienceLevelList(const ExperienceTracker *tracker) const;	// 0x00288C34
	// The level after the one with this key in the list, or NULL.
	const ExperienceLevel *FindNextLevelInList(const ExperienceLevelList *list, NameKeyType levelKey);	// 0x002897A8
	// The final override of the level with this key, or NULL.
	const ExperienceLevel *FindFinalLevelByKey(NameKeyType levelKey);	// 0x0028951F
	// Whether the tracker has not yet earned the experience its current level requires.
	Bool IsValid(ExperienceLevelHandle handle) const;	// 0x0028891F
	Int GetLevelRank(ExperienceLevelHandle handle) const;
	Int GetRequiredExperience(ExperienceLevelHandle handle) const;
	Int GetExperienceAwardForLevel(ExperienceLevelHandle handle) const;
	Bool NeedsMoreExperience(const ExperienceTracker *tracker) const;
	// Experience the tracker still lacks for the given level.
	Int ExperienceShortfall(const ExperienceTracker *tracker, Int level, Int *outValue) const;
	// Experience left before the tracker reaches its next level; reports that level's value through outValue when given.
	Int ExperienceUntilNextLevel(const ExperienceTracker *tracker, Int *outValue);

	char m_unk00[0x14];
	std::vector<ExperienceScalarTable *> m_scalarTables;				// 0x14
	ExperienceScalarTable *m_defaultScalarTable;						// 0x20
};

extern ExperienceLevelStore *TheExperienceLevelStore;

#endif
