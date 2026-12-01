// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0055FA5F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "GameClient/FXParticleSystem/StreakDrawModuleTemplate.h"
#include "GameClient/FXParticleSystem/QuadDrawModuleTemplate.h"
#include "GameClient/FXParticleSystem/ButterflyDrawModuleTemplate.h"

// FUNCTION: BFME2 0x0055FA5F size=216 name=?Rva0055FA5FWriteHeader@@YAXPBXPAVFile@@PAI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055FD2F size=18 name=?parse@StreakDrawModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::StreakDrawModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] = {
		{ NULL, NULL, NULL, 0 }
	};
	ini->initFromINI(this, dataFieldParse);
}

// FUNCTION: BFME2 0x0055FD6B size=909 name=?doParticles@StreakDrawModule@FXParticleSystem@@UAEHAAVRenderInfoClass@@PAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00560129 size=12 name=?touch@Rva00560129SingletonTouch@@QAEPAU1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056017F size=18 name=?parse@QuadDrawModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::QuadDrawModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] = {
		{ NULL, NULL, NULL, 0 }
	};
	ini->initFromINI(this, dataFieldParse);
}

// FUNCTION: BFME2 0x005601D9 size=2114 name=?doParticles@QuadDrawModule@FXParticleSystem@@UAEHAAVRenderInfoClass@@PAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00560A4C size=12 name=?rva00560A4C@Rva00560A4C@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00560A9F size=18 name=?parse@ButterflyDrawModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::ButterflyDrawModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] = {
		{ NULL, NULL, NULL, 0 }
	};
	ini->initFromINI(this, dataFieldParse);
}

