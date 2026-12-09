// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001EA3AE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "GameLogic/Object/LocomotorSet.h"

// FUNCTION: BFME2 0x001EA3AE size=70 name=?rva001EA3AE@LocomotorSet@@QAEXPAVINI@@PAVThingTemplate@@@Z evidence=S:strong (caller-this+own-this-calls) tier=B hypothesis:mm1-gap-unit
void LocomotorSet::rva001EA3AE(INI *ini, ThingTemplate *tt)
{
	static const FieldParse myFieldParse[] =
	{
		{ "Speed", INI::parseReal, 0, offsetof(LocomotorSet, m_unk0x20) },
		{ "Condition", INI::parseAsciiString, 0, offsetof(LocomotorSet, m_unk0x1C) },
		{ "Locomotor", INI::parseAsciiString, 0, offsetof(LocomotorSet, m_unk0x18) },
		{ 0, 0, 0, 0 }
	};

	m_unk0x18 = "";
	m_unk0x1C = "";
	m_unk0x20 = 0.0f;
	ini->initFromINI(this, myFieldParse);
	setLocomotorAndBaseSpeed(ini, tt);
}
