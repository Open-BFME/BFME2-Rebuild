// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0033A3EE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0033A3EE size=6 name=?Rva0033A3EEGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
extern const char *g_rva0033A3F4Table[];

const char *const *getSideNames()
{
	return g_rva0033A3F4Table;
}

// FUNCTION: BFME2 0x0033A3F4 size=60 name=?Rva0033A3F4Lookup@@YAHABVAsciiString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0033A430 size=6 name=?rva0033A430@Rva0033A430@@QAEPAHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0033A436 size=8 name=?get@Rva0033A436MovsxByteField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include "Common/AsciiString.h"

extern const char *const TheSideNames[7];

Int Rva0033A3F4Lookup(const AsciiString &name)
{
	if (name.compare("Goblins") == 0)
		return 5;
	for (Int i = 0; i < 7; ++i) {
		if (name.compareNoCase(TheSideNames[i]) == 0)
			return i;
	}
	return 7;
}
