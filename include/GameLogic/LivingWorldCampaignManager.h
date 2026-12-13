#pragma once

#include "Common/AsciiString.h"
#include "Common/GameType.h"

class LivingWorldCampaignManager
{
public:
	void StartNewCampaign(Int index);
	void StartNewCampaign(const AsciiString &name);

	UnsignedByte m_unrecoveredPrefix[44];
	Bool m_isEvil;

private:
	Int rva003B8E2B(const AsciiString &name);
};

extern LivingWorldCampaignManager *TheCampaignManager;
