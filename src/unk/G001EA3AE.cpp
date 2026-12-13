// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001EA3AE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001EA3AE size=70 name=?rva001EA3AE@LocomotorSet@@QAEXPAVINI@@PAVThingTemplate@@@Z evidence=S:strong (caller-this+own-this-calls) tier=B hypothesis:mm1-gap-unit
#include "GameLogic/Object/LocomotorSet.h"
#include "Common/INI.h"

extern const FieldParse TheLocomotorSetFieldParseTable[];

void LocomotorSet::parse(INI *ini, ThingTemplate *tt)
{
	m_unk0x18.set("");
	m_unk0x1C.set("");
	m_unk0x20 = 0.0f;
	ini->initFromINI(this, TheLocomotorSetFieldParseTable);
	setLocomotorAndBaseSpeed(ini, tt);
}
