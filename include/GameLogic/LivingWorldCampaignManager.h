#pragma once

#include "Common/AsciiString.h"
#include "Common/GameType.h"

class LivingWorldCampaign;

class LivingWorldCampaignManager
{
public:
	void *GetCampaign(int index);
	void StartNewCampaign(Int index);
	void StartNewCampaign(const AsciiString &name);

	UnsignedByte m_unrecoveredPrefix[20];
	LivingWorldCampaign **m_campaigns;
	UnsignedByte m_unrecoveredMiddle[20];
	Bool m_isEvil;

private:
	Int rva003B8E2B(const AsciiString &name);
};

extern LivingWorldCampaignManager *TheCampaignManager;
