#pragma once

// CombatChainEntry.h: one entry of a parsed combat chain definition. SIZE 0x84.

struct CombatChainEntry
{
	int m_id;
	unsigned char m_first[64];
	unsigned char m_second[64];

	CombatChainEntry();
	CombatChainEntry& operator=(const CombatChainEntry& other);
};
