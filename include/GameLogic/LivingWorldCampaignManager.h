#pragma once

#include <stddef.h>
#include <vector>
#include "Common/AsciiString.h"
#include "Common/GameType.h"

class LivingWorldCampaign;

class LivingWorldCampaignManager
{
public:
	void *GetCampaign(int index);
	void StartNewCampaign(Int index);
	void StartNewCampaign(const AsciiString &name);

	UnsignedByte m_unrecoveredPrefix[0x10];
	Int m_currentCampaignIndex;	// +0x10, stored by StartNewCampaign(Int) 0x003B8C06 once the index is in range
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
