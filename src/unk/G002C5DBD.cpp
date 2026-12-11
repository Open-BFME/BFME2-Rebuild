// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002C5DBD name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <new>
#include <vector>
#include "Common/AsciiString.h"
#include "Common/INI.h"
#include "Common/INIException.h"

int getAITargetTypeFromName(const char *name);

static const char *const targetTypeNames[] = {
	"ENEMY_STRUCTURE",
	"DEFENSIVE",
	"OPPORTUNITY",
	"EXPANSION",
	"TARGETLESS",
	0
};

// FUNCTION: BFME2 0x002C5DBD size=19 name=?Rva002C5DBD@@YAHPBDPBVAsciiString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C5DBD(const char *text, const AsciiString *name)
{
	return name->compare(text) == 0;
}

// FUNCTION: BFME2 0x002C5DD0 size=112 name=?getAITargetTypeFromName@@YAHPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int getAITargetTypeFromName(const char *name)
{
	int type = -1;
	if (name) {
		for (int i = 0; i < 5; ++i) {
			if (AsciiString(targetTypeNames[i]).compare(name) == 0) {
				type = i;
				break;
			}
		}
	}
	if (type == -1) {
		throw INIException(2, "invalid AITARGET\n");
	}
	return type;
}

// FUNCTION: BFME2 0x002C5E40 size=79 name=?Rva002C5E40_ParseAITarget@INI@@SAXPAV1@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void INI::Rva002C5E40_ParseAITarget(INI *ini, void *instance, void *store, const void *userData)
{
	*static_cast<int *>(store) = getAITargetTypeFromName(ini->getNextAsciiString().str());
}

// FUNCTION: BFME2 0x002C5E8F size=54 name=?Rva002C5E8F_ParseAITargetList@INI@@SAXPAV1@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void INI::Rva002C5E8F_ParseAITargetList(INI *ini, void *instance, void *store, const void *userData)
{
	for (const char *token = ini->getNextToken(); token; token = ini->getNextTokenOrNull()) {
		int type = getAITargetTypeFromName(token);
		static_cast<_STL::vector<int> *>(store)->push_back(type);
	}
}
// FUNCTION: BFME2 0x002C5EC5 size=36 name=?set@Rva00160CE0@@QAEAAV1@HHD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002C5EE9 size=7 name=?get@Rva002C5EE9LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
