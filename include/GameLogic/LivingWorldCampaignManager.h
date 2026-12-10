#pragma once

#include "Common/AsciiString.h"
#include "Common/GameType.h"

class LivingWorldCampaignManager
{
public:
	void StartNewCampaign(Int index);
	void StartNewCampaign(const AsciiString &name);

private:
	Int rva003B8E2B(const AsciiString &name);
};
