// cl: /O1
#include "Common/INI.h"
#include "Common/Xfer.h"
#include "Common/INI/FieldParse.h"
#include "GameClient/FXParticleSystem.h"
#include "GameClient/FXParticleSystem/ModuleInfos.h"
#include "Draft/FXParticleSystem/LifeEventModuleInfo.h"
#include "Draft/FXParticleSystem/TerrainCollisionModuleInfo.h"

Xfer &xferRandomVariable(Xfer &xfer, GameClientRandomVariable &variable);
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005625C5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005625C5 size=665 name=?writeINI@RenderObjectUpdateModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056285E size=7 name=?get@Rva0056285EByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00562865 size=12 name=?address@Rva00562865Receiver@@QAEPAXI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00562871 size=194 name=?DoXfer@RenderObjectDrawModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::RenderObjectDrawModuleInfo::DoXfer(Xfer &xfer)
{
	xfer.Version1();
	xfer == m_multiRenderObjects;
	xfer == m_renderGroup1;
	xfer == m_numObjects1;
	xfer == m_percent1;
	XferParticleShaderType(&xfer, &m_shader1);
	xfer == m_renderGroup2;
	xfer == m_numObjects2;
	xfer == m_percent2;
	XferParticleShaderType(&xfer, &m_shader2);
	xfer == m_renderGroup3;
	xfer == m_numObjects3;
	xfer == m_percent3;
	XferParticleShaderType(&xfer, &m_shader3);
	xfer == m_sinkOnTerrainCollision;
	xfer == m_sinkRate;
}
// FUNCTION: BFME2 0x00562933 size=18 name=?parse@RenderObjectDrawModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::RenderObjectDrawModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "MultiRenderObjects", INI::parseBool, 0, offsetof(RenderObjectDrawModuleTemplate, m_multiRenderObjects) },
		{ "RenderGroup1", INI::parseAsciiString, 0, offsetof(RenderObjectDrawModuleTemplate, m_renderGroup1) },
		{ "NumObjects1", INI::parseInt, 0, offsetof(RenderObjectDrawModuleTemplate, m_numObjects1) },
		{ "Percent1", INI::parseReal, 0, offsetof(RenderObjectDrawModuleTemplate, m_percent1) },
		{ "Shader1", INI::parseIndexList, ParticleShaderTypeNames, offsetof(RenderObjectDrawModuleTemplate, m_shader1) },
		{ "RenderGroup2", INI::parseAsciiString, 0, offsetof(RenderObjectDrawModuleTemplate, m_renderGroup2) },
		{ "NumObjects2", INI::parseInt, 0, offsetof(RenderObjectDrawModuleTemplate, m_numObjects2) },
		{ "Percent2", INI::parseReal, 0, offsetof(RenderObjectDrawModuleTemplate, m_percent2) },
		{ "Shader2", INI::parseIndexList, ParticleShaderTypeNames, offsetof(RenderObjectDrawModuleTemplate, m_shader2) },
		{ "RenderGroup3", INI::parseAsciiString, 0, offsetof(RenderObjectDrawModuleTemplate, m_renderGroup3) },
		{ "NumObjects3", INI::parseInt, 0, offsetof(RenderObjectDrawModuleTemplate, m_numObjects3) },
		{ "Percent3", INI::parseReal, 0, offsetof(RenderObjectDrawModuleTemplate, m_percent3) },
		{ "Shader3", INI::parseIndexList, ParticleShaderTypeNames, offsetof(RenderObjectDrawModuleTemplate, m_shader3) },
		{ "SinkOnTerrainCollision", INI::parseBool, 0, offsetof(RenderObjectDrawModuleTemplate, m_sinkOnTerrainCollision) },
		{ "SinkRate", INI::parseReal, 0, offsetof(RenderObjectDrawModuleTemplate, m_sinkRate) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, dataFieldParse);
}
// FUNCTION: BFME2 0x00562945 size=28 name=?rva00562945@Rva00562945@@UAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005629B7 size=506 name=??D@YA?AVMatrix3x3@@ABV0@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00562BF7 size=484 name=?rva00562BF7@Rva00562BF7Owner@@QAE?AVAsciiString@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00562DDB size=1820 name=?doParticles@RenderObjectDrawModule@FXParticleSystem@@UAEHAAVRenderInfoClass@@PAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005635C1 size=12 name=?touch@Rva005635C1SingletonTouch@@QAEPAU1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563655 size=675 name=?writeINI@RenderObjectDrawModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005638F8 size=18 name=?parse@GpuDrawModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::GpuDrawModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "FramesPerRow", INI::parseInt, 0, offsetof(GpuDrawModuleTemplate, m_first) },
		{ "TotalFrames", INI::parseInt, 0, offsetof(GpuDrawModuleTemplate, m_second) },
		{ "DetailTexture", INI::parseAsciiString, 0, offsetof(GpuDrawModuleTemplate, m_name) },
		{ "SpeedMultiplier", INI::parseReal, 0, offsetof(GpuDrawModuleTemplate, m_scale) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, dataFieldParse);
}
// FUNCTION: BFME2 0x0056390A size=64 name=?DoXfer@GpuDrawModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::GpuDrawModuleInfo::DoXfer(Xfer &xfer)
{
	xfer.Version1();
	xfer == m_first;
	xfer == m_second;
	xfer == m_name;
	xfer == m_scale;
}
// FUNCTION: BFME2 0x0056394A size=27 name=?rva0056394A@Rva0056394A@@QAE?AVAsciiString@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563981 size=35 name=??0GpuDrawModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::GpuDrawModuleInfo::GpuDrawModuleInfo() : m_first(1), m_second(1), m_scale(1.0f) {}
// FUNCTION: BFME2 0x005639A4 size=779 name=?doParticles@GpuDrawModule@FXParticleSystem@@UAEHAAVRenderInfoClass@@PAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563D22 size=12 name=?touch@Rva00563D22SingletonTouch@@QAEPAU1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563D3F size=288 name=?writeINI@GpuDrawModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563E5F size=6 name=?enable@Rva00563E5FFields@@QAEPAU1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563E65 size=13 name=?set@Rva00563E65DwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563E72 size=54 name=?DoXfer@LifeEventModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::LifeEventModuleInfo::DoXfer(Xfer &xfer)
{
	if (!xfer.IsLightCRC())
	{
		xfer.Version1();
		xferRandomVariable(xfer, m_delay);
		xfer == m_eventFXName;
	}
}
// FUNCTION: BFME2 0x00563EBF size=18 name=?parse@LifeEventModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563ED1 size=82 name=?rva00563ED1@Rva00563ED1@@UAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563F34 size=84 name=?rva00563F34@FXGate@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00563F88 size=89 name=?xfer@ParticleLifeEventModule@@MAEXPAVXfer@@@Z evidence=P:provisional (snapshot-name-shared) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00564001 size=91 name=??0LifeEventModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056405C size=144 name=?rva0056405C@Rva0056405C@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056410F size=46 name=?getEventFX@LifeEventModuleInfo@FXParticleSystem@@QAEPBVFXList@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00564284 size=216 name=?Rva00564284WriteHeader@@YAXPBXPAVFile@@PAI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056435C size=258 name=?writeINI@LifeEventModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056445E size=57 name=?DoXfer@TerrainCollisionModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::TerrainCollisionModuleInfo::DoXfer(Xfer &xfer)
{
	xfer.Version1();
	xferRandomVariable(xfer, m_delay);
	xfer == m_eventFXName;
	xfer == m_flag;
}
// FUNCTION: BFME2 0x00564497 size=18 name=?parse@TerrainCollisionModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005644A9 size=96 name=?rva005644A9@Rva005644A9@@UAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00564522 size=45 name=?xfer@ParticleTerrainCollisionModuleInfo@@QAEXPAVXfer@@@Z evidence=S:strong (vtable-slot) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056454F size=79 name=?xfer@ParticleTerrainCollisionModule@@MAEXPAVXfer@@@Z evidence=P:provisional (snapshot-name-shared) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056459E size=96 name=??0TerrainCollisionModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005645FE size=144 name=?rva005645FE@Rva005645FE@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056468E size=46 name=?getEventFX@TerrainCollisionModuleInfo@FXParticleSystem@@QAEPBVFXList@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00564743 size=443 name=?rva00564743@Rva00564743@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056499B size=285 name=?writeINI@TerrainCollisionModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00564AB8 size=78 name=?rva00564AB8@Rva00564AB8@@QAEXPAVCoord3D@@PBX1@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00564B06 size=4 name=?get@Rva00564B06ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

