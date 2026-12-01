// AIUpgrade.h: an upgrade the skirmish AI can ask to have researched. Its virtual table starts with AIBuildable's slots,
// several of them inherited unchanged. Only what a caller needs is declared; the members past the base are not typed yet.
#pragma once
#ifndef BFME2_AIUPGRADE_H
#define BFME2_AIUPGRADE_H

#include "GameLogic/SkirmishAI/AIBuildable.h"

class AIUpgrade : public AIBuildable
{
public:
	// The factory unlock heuristic looks this object up to find the owning player.
	ObjectID getBuilderID() const { return static_cast<ObjectID>(m_unk0x08); }
};

#endif
