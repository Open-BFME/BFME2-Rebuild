// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00381CED name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <string.h>
#include "GameClient/AptMpGameSetup.h"

// FUNCTION: BFME2 0x00381CED size=21 name=?rva00381CED@Rva00381CED@@QAEXPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00381CED::rva00381CED(void *src)
{
	memcpy(m_rules, src, sizeof(m_rules));
}
// FUNCTION: BFME2 0x00381D02 size=24 name=?rva00381D02@Rva00381D02@@QAEXPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00381D02::rva00381D02(void *src)
{
	memcpy(m_block, src, sizeof(m_block));
}
// FUNCTION: BFME2 0x00381D1A size=19 name=?rva00381D1A@Rva00381D1A@@QAEPAXPAH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void *Rva00381D1A::rva00381D1A(int *size)
{
	*size = 16;
	return m_block;
}
// FUNCTION: BFME2 0x00381D2D size=7 name=?get@Rva00381D2DDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00381D2DDwordField::get() const
{
	return m_value;
}
