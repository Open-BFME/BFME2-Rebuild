// AIDozerAssignment.h: a single entry from the dozer assignment definition,
// holding the side name and the unit that side's AI uses as its dozer. The
// definition parser fills both strings from the Side and Unit tokens and the
// caller then stores the unit under the side's name key.
#pragma once
#ifndef BFME2_AIDOZERASSIGNMENT_H
#define BFME2_AIDOZERASSIGNMENT_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"

class AIDozerAssignment
{
public:
	AsciiString m_side;	// the Side token, turned into the map key by the caller
	AsciiString m_unit;	// the Unit token, stored as the map value by the caller
};
typedef char AIDozerAssignmentSize[(sizeof(AIDozerAssignment) == 0x8) ? 1 : -1];

#endif
