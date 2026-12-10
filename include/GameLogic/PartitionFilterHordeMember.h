#pragma once
#include "GameLogic/PartitionFilter.h"
class HordeContainInterface;
// Accepts the objects a horde has a spot for (or, with m_match false, the ones it has none for); a missing horde
// accepts everything. Target facts: allow is `!m_horde || (m_horde->hasSpotForUnit(other) == m_match)`, with the
// horde at +8 and the match byte at +0xC.
class PartitionFilterHordeMember : public PartitionFilter
{
public:
 PartitionFilterHordeMember(HordeContainInterface *horde, bool match) : m_horde(horde), m_match(match) {}
 virtual bool allow(Object *);
 HordeContainInterface *m_horde;	// 0x08
 bool m_match;	// 0x0C
};
// SIZE 0x10
