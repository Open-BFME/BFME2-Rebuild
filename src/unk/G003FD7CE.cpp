// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003FD7CE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "GameClient/LivingWorldAnimObjects.h"

// FUNCTION: BFME2 0x003FD7CE size=95 name=?Rva003FD7CEParse@@YAXPAVINI@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// Looks up the named animation object and parses its block into it.
void Rva003FD7CEParse(INI *ini)
{
	const char *name = ini->getNextToken(0);
	if (name != 0) {
		Rva003FD789 *object = TheLivingWorldAnimObjectStore->rva0021294A(AsciiString(name));
		ini->initFromINI(object, TheLivingWorldAnimObjectFieldParseTable);
	}
}

// FUNCTION: BFME2 0x003FD849 size=346 name=?rva003FD849@Rva003FD849@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
