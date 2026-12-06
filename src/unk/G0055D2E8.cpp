// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0055D2E8 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/FXParticleSystem/SphereEmissionVolumeModuleTemplate.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

// FUNCTION: BFME2 0x0055D2E8 size=223 name=?writeINI@BoxEmissionVolumeModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055D3C7 size=18 name=?parse@SphereEmissionVolumeModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::SphereEmissionVolumeModuleTemplate::parse(INI *ini)
{
	static const FieldParse fieldParse[] =
	{
		{ "IsHollow", INI::parseBool, 0, offsetof(SphereEmissionVolumeModuleTemplate, m_isHollow) },
		{ "Radius", INI::parseReal, 0, offsetof(SphereEmissionVolumeModuleTemplate, m_radius) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, fieldParse);
}
// FUNCTION: BFME2 0x0055D3D9 size=28 name=?t4IsZero005F4180@@YAHPBM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int IsFloatZero(const float *value)
{
	return *value == 0.0f;
}
