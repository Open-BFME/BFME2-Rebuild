#pragma once
#ifndef BFME2_LIVINGWORLDBUILDINGTEMPLATE_H
#define BFME2_LIVINGWORLDBUILDINGTEMPLATE_H

#include "Common/GameType.h"

class LivingWorldBuildingTemplate
{
public:
	Int getBuildingType() const { return m_buildingType; }

private:
	UnsignedByte m_unk0x00[0x2C];
	Int m_buildingType;
};

#endif
