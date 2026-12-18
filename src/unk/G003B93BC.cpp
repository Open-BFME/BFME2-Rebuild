// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003B93BC name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/SubsystemLegend.h"

extern bool BFME2PreferLocalFiles;

// FUNCTION: BFME2 0x003B93BC size=68 name=?rva003B93BC@Rva003B93BC@@QAEPAUBfmePod104@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003B9400 size=10 name=?Rva003B9400Set@@YAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
extern bool BfmeFormationPreviewUseDecals;

void setFormationPreviewUseDecals(bool useDecals)
{
	BfmeFormationPreviewUseDecals = useDecals;
}

// FUNCTION: BFME2 0x003B940A size=4 name=?rva003B940A@Rva003B940A@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003B940E size=10 name=?setSkipCinematicSubsystemExclusions@@YAXE@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setSkipCinematicSubsystemExclusions(UnsignedByte skip)
{
    TheSubsystemLegendSkipCinematicExclusions = skip;
}

// FUNCTION: BFME2 0x003B9418 size=9 name=?rva003B9418@Rva003B940A@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003B9421 size=10 name=?rva003B9421@Rva003B940A@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003B942B size=8 name=?Rva003B942BSetPreferLocalFiles@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva003B942BSetPreferLocalFiles()
{
	BFME2PreferLocalFiles = true;
}

// FUNCTION: BFME2 0x003B9433 size=10 name=?Rva003B9433@@YAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003B9455 size=9 name=?parsePreferLocalFiles@@YAHQAPADH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int parsePreferLocalFiles(char *args[], int index)
{
	BFME2PreferLocalFiles = true;
	return 1;
}
