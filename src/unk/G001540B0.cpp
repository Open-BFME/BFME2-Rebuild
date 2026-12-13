// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001540B0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001540B0 size=20 name=?Floor@WWMath@@SAMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001540D0 size=65 name=??YRectClass@@QAEAAV0@ABVVector2@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00154120 size=112 name=??YRectClass@@QAEAAV0@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "WWMath/RectClass.h"

RectClass &RectClass::operator+=(const Vector2 &offset)
{
	Left += offset.X;
	Top += offset.Y;
	Right += offset.X;
	Bottom += offset.Y;
	return *this;
}
