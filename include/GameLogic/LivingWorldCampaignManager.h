#pragma once

#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/Vector.h"

class LivingWorldCampaign;

class LivingWorldCampaignManager
{
public:
	void StartNewCampaign(Int index);
	void StartNewCampaign(const AsciiString &name);

	UnsignedByte m_unrecoveredPrefix[0x10];
	Int m_currentCampaignIndex;	// +0x10, stored by StartNewCampaign(Int) 0x003B8C06 once the index is in range
	_STL::vector<LivingWorldCampaign *> m_campaigns;	// +0x14, GetCampaign 0x003B8BF9 indexes it, rva003B8E2B 0x003B8E2B walks it
	UnsignedByte m_unk0x20[0xC];
	Bool m_isEvil;

private:
	Int rva003B8E2B(const AsciiString &name);
};

extern LivingWorldCampaignManager *TheCampaignManager;
