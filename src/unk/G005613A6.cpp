// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005613A6 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Xfer.h"
#include "GameClient/FXParticleSystem/ModuleInfos.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "GameClient/FXParticleSystem/RenderObjectUpdateModuleTemplate.h"

Xfer &xferRandomVariable(Xfer &xfer, GameClientRandomVariable &variable);

// FUNCTION: BFME2 0x005613A6 size=12 name=?rva005613A6@Rva005613A6@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056141C size=18 name=?parse@LightningDrawModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::LightningDrawModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "OffsetX", INI::parseGameClientRandomVariable, 0, offsetof(LightningDrawModuleTemplate, m_offsetX) },
		{ "OffsetY", INI::parseGameClientRandomVariable, 0, offsetof(LightningDrawModuleTemplate, m_offsetY) },
		{ "OffsetZ", INI::parseGameClientRandomVariable, 0, offsetof(LightningDrawModuleTemplate, m_offsetZ) },
		{ "MultiChance", INI::parseReal, 0, offsetof(LightningDrawModuleTemplate, m_multiChance) },
		{ "TileTexture", INI::parseBool, 0, offsetof(LightningDrawModuleTemplate, m_tileTexture) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, dataFieldParse);
}

// FUNCTION: BFME2 0x0056142E size=171 name=??0LightningDrawModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005614D9 size=78 name=?DoXfer@LightningDrawModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::LightningDrawModuleInfo::DoXfer(Xfer &xfer)
{
	xfer.Version1();
	xferRandomVariable(xfer, m_offsetX);
	xferRandomVariable(xfer, m_offsetY);
	xferRandomVariable(xfer, m_offsetZ);
	xfer == m_multiChance;
	xfer == m_tileTexture;
}

// FUNCTION: BFME2 0x00561527 size=28 name=?rva00561527@Rva00561527@@UAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00561564 size=1744 name=?doParticles@LightningDrawModule@FXParticleSystem@@UAEHAAVRenderInfoClass@@PAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00561D31 size=12 name=?rva00561D31@Rva00561D3D@@QAEPAV1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00561DB3 size=340 name=?writeINI@LightningDrawModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00561F07 size=7 name=?get@Rva00561F07FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00561F0E size=18 name=?parse@RenderObjectUpdateModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::RenderObjectUpdateModuleTemplate::parse(INI *ini)
{
	static const char *rotationTypeNames[] =
	{
		"NONE", "ROTATION_OFF", "ROTATE_X", "ROTATE_Y", "ROTATE_Z", "ROTATE_V", 0
	};
	static const FieldParse dataFieldParse[] =
	{
		{ "StartSizeX", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_startSizeX) },
		{ "StartSizeY", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_startSizeY) },
		{ "StartSizeZ", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_startSizeZ) },
		{ "SizeRateX", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_sizeRateX) },
		{ "SizeRateY", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_sizeRateY) },
		{ "SizeRateZ", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_sizeRateZ) },
		{ "SizeDampingX", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_sizeDampingX) },
		{ "SizeDampingY", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_sizeDampingY) },
		{ "SizeDampingZ", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_sizeDampingZ) },
		{ "AngleZ", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_angleZ) },
		{ "AngularRateZ", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_angularRateZ) },
		{ "AngularDamping", INI::parseGameClientRandomVariable, 0, offsetof(RenderObjectUpdateModuleTemplate, m_angularDamping) },
		{ "Rotation", INI::parseIndexList, rotationTypeNames, offsetof(RenderObjectUpdateModuleTemplate, m_rotation) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, dataFieldParse);
}
