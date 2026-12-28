#pragma once

#include <stddef.h>
#include <vector>
#include "Common/AsciiString.h"
#include "Common/GameType.h"

class LivingWorldCampaign;

class LivingWorldCampaignManager
{
public:
	Int GetCampaignIndex(const LivingWorldCampaign *campaign);
	void *GetCampaign(int index);
	void StartNewCampaign(Int index);
	void StartNewCampaign(const AsciiString &name);

	UnsignedByte m_unrecoveredPrefix[20];
	_STL::vector<LivingWorldCampaign *> m_campaigns;
	UnsignedByte m_unrecoveredMiddle[12];
	Bool m_isEvil;

private:
	Int rva003B8E2B(const AsciiString &name);
};

typedef char LivingWorldCampaignManagerSize[(sizeof(LivingWorldCampaignManager) == 0x30) ? 1 : -1];
typedef char LivingWorldCampaignManagerCampaignsOffset[(offsetof(LivingWorldCampaignManager, m_campaigns) == 0x14) ? 1 : -1];
typedef char LivingWorldCampaignManagerIsEvilOffset[(offsetof(LivingWorldCampaignManager, m_isEvil) == 0x2C) ? 1 : -1];

extern LivingWorldCampaignManager *TheCampaignManager;
