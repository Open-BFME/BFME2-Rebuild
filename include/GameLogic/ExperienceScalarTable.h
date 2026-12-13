// ExperienceScalarTable.h: a named table of experience scalars, one per rank. SIZE 0x10.
//
// Target facts (code RVAs): FindExperienceScalarTableByName 0x00288AF2 compares each table's
// +0x0C string with the name asked for; the tracker's helper constructor 0x0039AE30 keeps the
// table, and indexFor 0x0039AE92 / the scalar lookup 0x0039B145 read the vector at +0x00.
#pragma once
#ifndef BFME2_EXPERIENCESCALARTABLE_H
#define BFME2_EXPERIENCESCALARTABLE_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "Common/AsciiString.h"

class ExperienceScalarTable
{
public:
	std::vector<Real> m_scalars;										// 0x00
	AsciiString m_name;													// 0x0C
};
// SIZE 0x10
typedef char ExperienceScalarTable_size[(sizeof(ExperienceScalarTable) == 0x10) ? 1 : -1];

#endif
