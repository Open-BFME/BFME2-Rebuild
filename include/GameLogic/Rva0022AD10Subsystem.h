// Rva0022AD10Subsystem.h: the subsystem behind TheFormationAssistant.
// Original name not recovered. Only the flag the script conditions read is laid out.
#pragma once
#ifndef BFME2_RVA0022AD10SUBSYSTEM_H
#define BFME2_RVA0022AD10SUBSYSTEM_H

#include "Common/GameType.h"

class Rva0022AD10Subsystem
{
public:
	UnsignedByte m_unknown00[52];
	Bool m_formationOrderIssued;	// the PLAYER_ISSUED_FORMATION_ORDER script condition returns it
};

extern Rva0022AD10Subsystem *TheFormationAssistant;

#endif
