// cl: /O1
#include "Common/NameKeyGenerator.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/BehaviorModule.h"
extern NameKeyGenerator *TheNameKeyGenerator;
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00486687 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00486687 size=108 name=?Rva00486687Find@@YAPAXPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
BehaviorModule *findRebuildHoleExposeDie(Object *object)
{
	static NameKeyType key = TheNameKeyGenerator->nameToKey("RebuildHoleExposeDie");
	for (BehaviorModule **module = object->m_behaviors; *module; ++module)
	{
		if ((*module)->getModuleNameKey() == key)
			return *module;
	}
	return 0;
}
