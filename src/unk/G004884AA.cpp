// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004884AA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004884AA size=13 name=?set@Rva004884AAByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004884B7 size=54 name=?rva004884B7@@YA_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include "GameLogic/Object.h"
#include "GameLogic/Module/AIUpdate.h"

Bool rva004884B7(Object *obj)
{
	AIUpdateInterface *ai = obj->getAI();
	WorkerAIInterface *worker = NULL;
	if (ai != NULL && ai->getDozerAIInterface() != NULL)
		worker = ai->getWorkerAIInterface();
	return worker != NULL;
}
