// CombatChainEntry.h: one slot of a combat chain definition (size 0x84): an id followed by
// two tables of sixteen entries, the first reset to -1 and the second to 0.
#pragma once

class Object;

struct CombatChainEntry
{
	int m_id;
	int m_slotsA[16];
	float m_slotsB[16];

	CombatChainEntry();
	float getPriorityForObject(const Object *object);
	CombatChainEntry &operator=(const CombatChainEntry &other);
};
