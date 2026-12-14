// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005F0236 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "Common/UnicodeString.h"
#include "GameClient/GameText.h"
#include "GameClient/StrategicTooltipLabel.h"

namespace StrategicInGameUI
{

enum LivingWorldBuildingType
{
	BUILDING_FORTRESS = 1,
	BUILDING_ARMORY = 2,
	BUILDING_FARM = 3,
	BUILDING_BARRACKS = 4
};


// FUNCTION: BFME2 0x005F0236 size=71 name=?GetTooltipText@StrategicInGameUI@@YA?AVUnicodeString@@W4LivingWorldBuildingType@1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UnicodeString GetTooltipText(LivingWorldBuildingType type)
{
	static const TooltipLabel s_buildingTooltips[4] =
	{
		{ BUILDING_FORTRESS, "STRATEGICHUD:FortressStructureArchetypeTooltip" },
		{ BUILDING_ARMORY, "STRATEGICHUD:ArmoryStructureArchetypeTooltip" },
		{ BUILDING_FARM, "STRATEGICHUD:FarmStructureArchetypeTooltip" },
		{ BUILDING_BARRACKS, "STRATEGICHUD:BarracksStructureArchetypeTooltip" }
	};
	for (unsigned i = 0; i < 4; ++i)
		if (s_buildingTooltips[i].key == type)
			return TheGameText->fetch(s_buildingTooltips[i].label, 0);
	return UnicodeString::TheEmptyString;
}

// FUNCTION: BFME2 0x005F027D size=71 name=?GetTooltipText@StrategicInGameUI@@YA?AVUnicodeString@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UnicodeString GetTooltipText(int type)
{
	static const TooltipLabel s_unitTooltips[6] =
	{
		{ 0, "STRATEGICHUD:InfantryUnitArchetypeTooltip" },
		{ 1, "STRATEGICHUD:ArcherUnitArchetypeTooltip" },
		{ 2, "STRATEGICHUD:PikemanUnitArchetypeTooltip" },
		{ 3, "STRATEGICHUD:CavalryUnitArchetypeTooltip" },
		{ 5, "STRATEGICHUD:HeroUnitArchetypeTooltip" },
		{ 6, "STRATEGICHUD:FortressStructureArchetypeTooltip" }
	};
	for (unsigned i = 0; i < 6; ++i)
		if (s_unitTooltips[i].key == type)
			return TheGameText->fetch(s_unitTooltips[i].label, 0);
	return UnicodeString::TheEmptyString;
}

}

// FUNCTION: BFME2 0x005F02E0 size=56 name=?GetButtonImage@StrategicInGameUI@@YAPBVImage@@PAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005F031D size=102 name=?GetButtonImage@StrategicInGameUI@@YAPBVImage@@PAURva005D2355In@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005F0383 size=240 name=?GetButtonImage@StrategicInGameUI@@YAPBVImage@@PBUStrategicButtonImageView@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit