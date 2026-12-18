// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0004CAA7 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/WW3D.h"

// FUNCTION: BFME2 0x0004CAA7 size=10 name=?rva0004CAA7@@YAXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0004CAB1 size=6 name=?Rva0004CAB1GetByte@@YAEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0004CAB7 size=6 name=?Rva0004CAB7GetByte@@YAEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned char Rva0004CAB7GetByte()
{
	return WW3D::Are_Static_Sort_Lists_Enabled();
}

// FUNCTION: BFME2 0x0004CABD size=20 name=?get@ParticleSystem@@QBEHXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0004CAD1 size=19 name=?Fabs@WWMath@@SAMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/Vector3.h"
extern Real (*const WWMathFabs)(Real) = &WWMath::Fabs;
// FUNCTION: BFME2 0x0004CAE4 size=24 name=?Set@Vector2@@QAEXMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/Vector2.h"

// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
extern void (Vector2::*const Vector2SetComponents)(Real, Real) = &Vector2::Set;

// FUNCTION: BFME2 0x0004CAFC size=10 name=?get@Rva004CAFCCmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
