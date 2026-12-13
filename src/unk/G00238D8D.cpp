// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00238D8D name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/PlaneClass.h"
#include "WWMath/SphereClass.h"

// FUNCTION: BFME2 0x00238D8D size=5 name=?disable@Rva00238D8DZeroSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00238D92 size=5 name=?enable@Rva00238D92OneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00238D9E size=61 name=?In_Front@PlaneClass@@QBE_NABVSphereClass@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool PlaneClass::In_Front(const SphereClass &sphere) const
{
	Real distance = (N.Z * sphere.Center.Z + N.Y * sphere.Center.Y) + N.X * sphere.Center.X - D;
	return distance >= sphere.Radius;
}

// FUNCTION: BFME2 0x00238E1B size=10 name=?rva00238E1B@GameClient@@QAEHXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
