// cl: /O2
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00625650 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/PartitionFilter.h"

// FUNCTION: BFME2 0x00625650 size=51 name=?forward009F29A0@BfmeWideForward009F29A0@@QAE?AUBfmeWideResult@@HHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00625690 size=54 name=?bfmeForwardWideB@PartitionManager@@QAE?AUBfmeWideResult@@HHHH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006256D0 size=32 name=?bfmeForwardResultA@PartitionManager@@QAE?AUBfmeResultA@@XZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006256F0 size=35 name=?bfmeForwardResultB@PartitionManager@@QAE?AUBfmeResultA@@H@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00625720 size=49 name=?allows@PartitionFilter@@QAE_NPAVObject@@@Z evidence=P:provisional (agent) tier=B hypothesis:mm1-gap-unit
bool PartitionFilter::allows(Object *obj)
{
	for (PartitionFilter *filter = this; filter; filter = filter->m_next)
	{
		if (!filter->allow(obj))
			return false;
	}
	return true;
}

// FUNCTION: BFME2 0x00625760 size=37 name=?getMask@Rva009F2AB0Mask@@QAEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
