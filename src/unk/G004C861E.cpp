// cl: /O1
// stlport46
#include "Common/INI.h"
#include "GameLogic/Module/SpecialPowerModule.h"
#include "GameLogic/Module/RepairSpecialPowerModuleData.h"
#include "GameLogic/Module/SplitHordeSpecialPower.h"
#include "GameLogic/Module/HordeContainInterface.h"
#include "GameLogic/Object.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004C861E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004C861E size=123 name=?doSpecialPower@SplitHordeSpecialPower@@UAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail releases the member buffer through the game's own deallocator, inline.
void __cdecl Rva00030830GameFree(Int *buffer);

namespace _STL
{
template <> _Vector_base<Int, allocator<Int> >::~_Vector_base()
{
	if (_M_start)
		Rva00030830GameFree(_M_start);
}
}

void SplitHordeSpecialPower::doSpecialPower(unsigned int commandOptions)
{
	Object *object = getObject();
	if (object->isDisabled())
		return;
	HordeContainInterface *horde = object->rva0028C197();
	if (horde == NULL)
		return;
	if (!horde->rva0046992C())
		return;
	_STL::vector<Int> members;
	horde->hordeSlot126(members);
}

// Field parse table for RepairSpecialPowerModuleData (decoded from retail image).
static const FieldParse s_repairSpecialPowerModuleDataFieldParse[] =
{
	{ 0, 0, 0, 0 }
};

// FUNCTION: BFME2 0x004C8699 size=27 name=?buildFieldParse@RepairSpecialPowerModuleData@@SAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void RepairSpecialPowerModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	SpecialPowerModuleData::buildFieldParse(parse);
	parse.add(s_repairSpecialPowerModuleDataFieldParse, 0);
}

