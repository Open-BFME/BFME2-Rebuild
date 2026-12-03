#pragma once

#include "Common/GameType.h"

// Unit counts and accumulated values gathered by the spell book's combat range scan.
class Rva005EE9CE
{
public:
	Rva005EE9CE *rva005EE9CE();

	UnsignedInt m_friendlyCount;
	Real m_friendlyValue;
	UnsignedInt m_enemyCount;
	Real m_enemyValue;
};

// The same counts compared field by field.
struct Rva005EE9E5Record
{
	Int m_friendlyCount;
	Real m_friendlyValue;
	Int m_enemyCount;
	Real m_enemyValue;
};

Int Rva005EE9E5(const Rva005EE9E5Record *first, const Rva005EE9E5Record *second);
