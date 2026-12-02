// AIStatCollector.h: per-player statistics collector owned by SkirmishAIManager.
// Retail allocates 0x38 bytes and stores each player's collector in the manager's map.
#pragma once
#ifndef BFME2_AISTATCOLLECTOR_H
#define BFME2_AISTATCOLLECTOR_H

#include "Common/GameType.h"
#include "Common/Xfer.h"
#include "GameLogic/SkirmishAI/SkirmishAIManager.h"

class AIStatCollector : public Rva002A8F24Record
{
public:
	void DoXfer(Xfer *xfer, Xfer::Version *version);

	unsigned char m_unk0x10[0x28];
};

typedef char AIStatCollectorSizeCheck[(sizeof(AIStatCollector) == 0x38) ? 1 : -1];

#endif
