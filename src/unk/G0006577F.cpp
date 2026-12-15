// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0006577F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0006577F size=45 name=?Thread_Safe_Set_Flag@FastCriticalSectionClass@@QAEXXZ evidence=X:map request (link / hybrid) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000657AC size=7 name=?apply@Rva000657ACDwordImmSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00065815 size=39 name=??0GenericMultiListClass@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "WWLib/multilist.h"

void LockFastCriticalSection(FastCriticalSectionClass *lock)
{
	lock->Thread_Safe_Set_Flag();
}

GenericMultiListClass *Create_Generic_Multi_List(void)
{
	return new GenericMultiListClass;
}
