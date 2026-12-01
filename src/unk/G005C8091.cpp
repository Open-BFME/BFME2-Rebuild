// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005C8091 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <math.h>
#include "WWMath/FloatToLong.h"
#include "Common/Rva005C8091.h"

// FUNCTION: BFME2 0x005C8091 size=12 name=?get@Rva005C8091DivAvgField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva005C8091DivAvgField::get() const
{
	return m_end - m_begin;
}

// FUNCTION: BFME2 0x005C809D size=12 name=?get@Rva005C809DImulAddField@@QBEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva005C809DImulAddField::get(int index) const
{
	return (int)(m_begin + index);
}

// FUNCTION: BFME2 0x005C80A9 size=12 name=?get@Rva005C80A9DivAvgField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva005C80A9DivAvgField::get() const
{
	return m_capacity - m_begin;
}

// FUNCTION: BFME2 0x005C80D1 size=138 name=?Rva005C80D1Cell@@YAXPBURva005C80D1Origin@@PBURva005C80D1Point@@MPAH2@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva005C80D1Cell(const Rva005C80D1Origin *origin, const Rva005C80D1Point *point, float cellSize, int *cellX, int *cellY)
{
	float inverse = 1.0f / cellSize;
	*cellX = Float_To_Long(ceilf((origin->x - point->x) * inverse));
	*cellY = Float_To_Long(ceilf((origin->y - point->y) * inverse));
}
