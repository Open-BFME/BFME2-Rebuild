#pragma once

#include "Common/AsciiString.h"
#include "Common/Vector.h"

class BuildingNuggetView;

class LivingWorldBuildingTemplate
{
public:
    BuildingNuggetView *findNugget(const AsciiString &name) const;

private:
    UnsignedByte m_unk0x00[0x30];
    _STL::vector<BuildingNuggetView *> m_nuggets;
};
