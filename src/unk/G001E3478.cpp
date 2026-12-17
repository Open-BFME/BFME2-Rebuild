// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001E3478 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Path.h"
#include "GameLogic/PathNode.h"

extern Real g_secondsPerLogicFrame;

// FUNCTION: BFME2 0x001E3478 size=5 name=?get@Rva001E3478MovzxByteField@@QBEIXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001E347D size=11 name=?rva001e347d@@YAMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Real rva001e347d(Real value)
{
	return g_secondsPerLogicFrame * value;
}

// FUNCTION: BFME2 0x001E3488 size=17 name=?rva001e3488@@YAMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Real rva001e3488(Real value)
{
	return g_secondsPerLogicFrame * g_secondsPerLogicFrame * value;
}
// FUNCTION: BFME2 0x001E3499 size=25 name=?stdAngleDiff@@YAMMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
float normalizeAngle(float angle);

float stdAngleDiff(float a, float b)
{
	return normalizeAngle(a - b);
}

// FUNCTION: BFME2 0x001E34B2 size=72 name=?rva001E34B2@Path@@QAE?AURva001E34B2Point@@XZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001E34FA size=23 name=?rva001E34FA@Path@@QAEHXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001E3511 size=27 name=?rva001E3511@Path@@QAEHXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
Int PathPoint::rva001E3511()
{
	if (node == NULL)
		return 0x7fffffff;

	if (node->m_next != NULL)
		return node->m_next->m_id;

	return node->m_id;
}

// FUNCTION: BFME2 0x001E352C size=16 name=?rva001E352C@Rva001E352C@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001E353C size=3 name=?rva001E353C@Rva001E353C@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001E353F size=10 name=?decrement@Rva001E353FFields@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
