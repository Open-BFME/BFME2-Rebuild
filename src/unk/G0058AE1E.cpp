// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0058AE1E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Object.h"
#include "GameLogic/Module/AIUpdate.h"
// FUNCTION: BFME2 0x0058AE1E size=24 name=?Rva0058AE1EHasVictim@@YG_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool __stdcall objectHasVictim(Object *object)
{
	return object->m_ai->getCurrentVictim() != NULL;
}
// FUNCTION: BFME2 0x0058AE53 size=99 name=?rva0058AE53@Rva0058AE53@@QAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0058AEB6 size=6 name=?Rva0058AEB6Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
