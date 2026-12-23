// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0055D525 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/FXParticleSystem/CylinderEmissionVolumeModuleTemplate.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

// FUNCTION: BFME2 0x0055D525 size=223 name=?writeINI@SphereEmissionVolumeModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055D604 size=18 name=?parse@CylinderEmissionVolumeModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::CylinderEmissionVolumeModuleTemplate::parse(INI *ini)
{
	static const FieldParse fieldParse[] =
	{
		{ "IsHollow", INI::parseBool, 0, offsetof(CylinderEmissionVolumeModuleTemplate, m_isHollow) },
		{ "Radius", INI::parseReal, 0, offsetof(CylinderEmissionVolumeModuleTemplate, m_radius) },
		{ "RadiusRate", INI::parseReal, 0, offsetof(CylinderEmissionVolumeModuleTemplate, m_radiusRate) },
		{ "Length", INI::parseReal, 0, offsetof(CylinderEmissionVolumeModuleTemplate, m_length) },
		{ "Offset", INI::parseCoord3D, 0, offsetof(CylinderEmissionVolumeModuleTemplate, m_offset) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, fieldParse);
}
