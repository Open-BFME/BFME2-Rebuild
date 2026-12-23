// cl: /O2
#include "WW3D2/ShaderClass.h"
#include "WWMath/Vector2i.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001541B0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001541B0 size=18 name=??9ShaderClass@@QAE_NABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
bool (ShaderClass::*ShaderClassNotEqual)(const ShaderClass &) = &ShaderClass::operator!=;
// FUNCTION: BFME2 0x001541D0 size=16 name=?Set@Vector2i@@QAEXHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Vector2i::Set(int i, int j)
{
	I = i;
	J = j;
}

// FUNCTION: BFME2 0x00154230 size=109 name=_rva0093D050 evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001542A0 size=38 name=?isThaiCharacter@@YAHG@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int isThaiCharacter(unsigned short character)
{
	return (character >= 0x0E01 && character <= 0x0E3A)
		|| (character >= 0x0E3F && character <= 0x0E5B);
}
