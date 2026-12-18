#include "Common/Dict.h"

extern Dict TheWorldDict;

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00085147 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00085147 size=7 name=?get@Rva00085147DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008514E size=6 name=?Rva0008514EGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Dict *getWorldDict()
{
	return &TheWorldDict;
}
// FUNCTION: BFME2 0x00085154 size=8 name=?disable@Rva00085154ByteZeroSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008515C size=17 name=_cosf evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008516D size=17 name=_sinf evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include <math.h>

float UseTrig(float x)
{
	return cosf(x) + sinf(x);
}
