// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004AC707 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/DestroyEnvironmentUpdate.h"
#include "GameLogic/Module/RainOfFireUpdate.h"

static RainOfFireUpdateInterface *findRainOfFireInterface(Object *object)
{
	BehaviorModule **module = object->getBehaviorModules();
	for (; *module; ++module)
	{
		RainOfFireUpdateInterface *rain = (*module)->getRainOfFireUpdateInterface();
		if (rain)
			return rain;
	}
	return 0;
}

// FUNCTION: BFME2 0x004AC707 size=27 name=?Rva004AC707@@YAHW4ObjectID@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
RainOfFireUpdateInterface *Rva004AC707(ObjectID id)
{
	Object *object = TheGameLogic->findObjectByID(id);
	if (object)
		return findRainOfFireInterface(object);
	return 0;
}

// FUNCTION: BFME2 0x004AC722 size=69 name=?rva004AC722@DestroyEnvironmentUpdate@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void DestroyEnvironmentUpdate::rva004AC722()
{
	if (m_unk0x24)
	{
		Object *object = TheGameLogic->findObjectByID(m_unk0x24);
		if (object)
		{
			RainOfFireUpdateInterface *rain = findRainOfFireInterface(object);
			if (rain)
			{
				rain->setScale(0.0f);
				TheGameLogic->destroyObject(object);
			}
		}
		m_unk0x24 = INVALID_ID;
	}
}
