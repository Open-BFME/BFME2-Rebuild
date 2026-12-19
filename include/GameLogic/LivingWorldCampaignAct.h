// LivingWorldCampaignAct.h: an act of a living-world campaign and the event records its INI block adds.
// The act's lists live in another unit; the parsers in LivingWorldCampaignObjects.cpp build one record
// each and hand it to the act. Each record's table holds only its deleting destructor; the fields are
// the offsets the records' INI tables fill.
#pragma once
#ifndef BFME2_LIVINGWORLDCAMPAIGNACT_H
#define BFME2_LIVINGWORLDCAMPAIGNACT_H

#include "Common/AsciiString.h"

class EnableRegionRecord
{
public:
	EnableRegionRecord() {}
	virtual ~EnableRegionRecord() {}

	AsciiString m_region;				// +0x04 Region
};

class LivingWorldCampaignAct
{
public:
	void addEnableRegion(const EnableRegionRecord &record);
};

#endif
