#include "Common/ThingTemplate.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/Module/BodyModule.h"
#include "GameLogic/Module/HordeContainInterface.h"
#include "GameLogic/Module/StancesBehavior.h"

NameKeyType Rva0045EE2CGet();

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D6FDE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005D6FDE size=7 name=?apply@Rva0005D6FDEDwordImmSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D6FE5 size=15 name=?rva005D6FE5@Rva005D6FE5@@QAEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D7011 size=377 name=?rva005D7011@HordeMeleeHoldGround@@QAE_NPAVObject@@@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D71C3 size=118 name=?rva005D71C3@Rva005D719C@@QAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D7272 size=118 name=?vfunc_0x18@Rva005D724B@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
bool __stdcall Rva005D7272Get(Object *object)
{
	UpdateModule *module = object->findUpdateModule(Rva0045EE2CGet());
	StancesBehavior *stances = static_cast<StancesBehavior *>(module);
	if (stances->rva0045ED4B() != 2)
	{
		if (object->getAI()->getCurrentVictim())
		{
			Real healthRatio;
			if (object->getTemplate()->isKindOf0x115())
				healthRatio = object->rva0028C197()->rva0046B850();
			else
				healthRatio = object->getBodyModule()->getHealthRatio();
			return healthRatio > 0.5f;
		}
	}
	return false;
}
