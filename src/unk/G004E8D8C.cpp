// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004E8D8C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "Common/INI.h"
#include "Common/INIException.h"

// FUNCTION: BFME2 0x004E8D8C size=90 name=?Rva004E8D8CParse@@YAXPAVINI@@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva004E8D8CParse(INI *ini, void *, void *store, const void *)
{
	Real *values = static_cast<Real *>(store);
	int count = 0;
	for (const char *token = ini->getNextToken(0); token; ++count) {
		if (count >= 16) {
			throw INIException(2, "In an AIKINDOF list, each type may only appear once\n");
		}
		values[count] = ini->scanReal(token);
		token = ini->getNextTokenOrNull(0);
	}
}

// FUNCTION: BFME2 0x004E8DE7 size=112 name=?getAIKindOfFromName@@YAHPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int getAIKindOfFromName(const char *name)
{
	static const char *names[] = {
		"INFANTRY", "ARCHER", "PIKEMAN", "CAVALRY",
		"CREEP", "CREEP_STRUCTURE", "STRUCTURE", "SIEGEWEAPON",
		"EXPLORABLE_AREA", "WALL", "HERO", "BATTLE_TOWER",
		"SHIP_BATTLESHIP", "SHIP_BOMBARD", "SHIP_TRANSPORT", "SHIP_SUICIDE"
	};
	int kind = -1;
	if (name) {
		for (int i = 0; i < 16; ++i) {
			if (AsciiString(names[i]).compare(name) == 0) {
				kind = i;
				break;
			}
		}
	}
	if (kind == -1)
		throw INIException(2, "invalid AI_KINDOF\n");
	return kind;
}

// FUNCTION: BFME2 0x004E8E57 size=79 name=?Rva004E8E57_ParseAIKindOf@INI@@SAXPAV1@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004E8EA6 size=88 name=?parseAIKindOfList@@YAXPAVINI@@PBDPAH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseAIKindOfList(INI *ini, const char *, int *kinds)
{
	int count = 0;
	for (const char *token = ini->getNextToken(0); token; ++count) {
		if (count >= 16) {
			throw INIException(2, "In an AIKINDOF list, each type may only appear once\n");
		}
		kinds[count] = getAIKindOfFromName(token);
		token = ini->getNextTokenOrNull(0);
	}
}

// FUNCTION: BFME2 0x004E8EFF size=56 name=?Rva004E8EFF_ParseDisabledSlots@INI@@SAXPAV1@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x004E8F37 size=63 name=?rva004E8F37@Rva004E8F37@@QAE_NPAVPlayer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004E8F76 size=65 name=?openAlliedGates@Rva004E8F37@@QAEXPBVPlayer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004E8FB7 size=63 name=?closeAlliedGates@Rva004E8F37@@QAEXPBVPlayer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
