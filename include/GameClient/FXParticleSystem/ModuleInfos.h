// ModuleInfos.h: FXParticleSystem module descriptions (the *ModuleInfo
// classes) and the module templates that carry them.
//
// Retail facts (game.dat 1.06):
// - An Info table has four slots: destructor, an empty slot, GetSnapshotName
//   and DoXfer.
// - The Info copy constructor and copy assignments below are declared and
//   written member by member, so that they are defined in retail order. The
//   render object update Info is exported, which gives it the vector deleting
//   destructor.
// - The export table names a template's tables `6BModuleTemplate@1@@` (offset 0)
//   and `6B?$CategoryModuleInfo@N@1@@` (offset 4, one slot). The Info base sits
//   at offset 8, and the template's copy assignment assigns only that base.
// - INI field tables give the member names: "OffsetX".."TileTexture" for the
//   lightning draw module, "StartSizeX".."Rotation" for the render object
//   update module, "MultiRenderObjects".."SinkRate" for the render object
//   draw module.
// - The render object draw Info is naturally aligned: its DoXfer transfers
//   a float at +0x8 and a string at +0x10, each behind a one-byte flag.
// - The streak draw Info holds only its vptr; its copy constructor is out of line
//   and non-throwing, so the template's copy constructor needs no unwind frame.
// - `#include <new>`: the vector deleting destructor calls operator delete[],
//   as for ModuleTemplate.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_MODULEINFOS_H
#define BFME2_FXPARTICLESYSTEM_MODULEINFOS_H

#include <new>
#include <stddef.h>
#include "Common/AsciiString.h"
#include "Common/RandomValue.h"
#include "GameClient/FXParticleSystem.h"
#include "GameClient/FXParticleSystem/ModuleTemplate.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocity.h"

class File;
class Xfer;

namespace FXParticleSystem {

class LightningDrawModuleInfo {
public:
	LightningDrawModuleInfo();
	virtual ~LightningDrawModuleInfo();
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);
	LightningDrawModuleInfo(const LightningDrawModuleInfo &that);
	LightningDrawModuleInfo &operator=(const LightningDrawModuleInfo &that);

	GameClientRandomVariable m_offsetX;
	GameClientRandomVariable m_offsetY;
	GameClientRandomVariable m_offsetZ;
	Real m_multiChance;
	Bool m_tileTexture;
};

class StreakDrawModuleInfo {
public:
	StreakDrawModuleInfo();
	virtual ~StreakDrawModuleInfo();
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);
	StreakDrawModuleInfo(const StreakDrawModuleInfo &that) throw();
};

enum RotationType
{
	ROTATION_NONE, ROTATION_OFF, ROTATE_X, ROTATE_Y, ROTATE_Z, ROTATE_V
};

class __declspec(dllexport) RenderObjectUpdateModuleInfo {
public:
	RenderObjectUpdateModuleInfo();
	virtual ~RenderObjectUpdateModuleInfo();
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);
	RenderObjectUpdateModuleInfo(const RenderObjectUpdateModuleInfo &that);
	RenderObjectUpdateModuleInfo &operator=(const RenderObjectUpdateModuleInfo &that);

	GameClientRandomVariable m_startSizeX;
	GameClientRandomVariable m_startSizeY;
	GameClientRandomVariable m_startSizeZ;
	GameClientRandomVariable m_sizeRateX;
	GameClientRandomVariable m_sizeRateY;
	GameClientRandomVariable m_sizeRateZ;
	GameClientRandomVariable m_sizeDampingX;
	GameClientRandomVariable m_sizeDampingY;
	GameClientRandomVariable m_sizeDampingZ;
	GameClientRandomVariable m_angleZ;
	GameClientRandomVariable m_angularRateZ;
	GameClientRandomVariable m_angularDamping;
	int m_rotation;	// a RotationType; XferRotationType transfers it as an int
};

class RenderObjectDrawModuleInfo {
public:
	RenderObjectDrawModuleInfo();
	virtual ~RenderObjectDrawModuleInfo();
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);

	Bool m_sinkOnTerrainCollision;
	Real m_sinkRate;
	Bool m_multiRenderObjects;
	AsciiString m_renderGroup1;
	Int m_numObjects1;
	Real m_percent1;
	Int m_shader1;	// ParticleShaderTypeNames
	AsciiString m_renderGroup2;
	Int m_numObjects2;
	Real m_percent2;
	Int m_shader2;
	AsciiString m_renderGroup3;
	Int m_numObjects3;
	Real m_percent3;
	Int m_shader3;
};

class GpuDrawModuleInfo {
public:
	GpuDrawModuleInfo();
	virtual ~GpuDrawModuleInfo();
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);

	int m_first;	// FramesPerRow
	int m_second;	// TotalFrames
	AsciiString m_name;	// DetailTexture
	float m_scale;	// SpeedMultiplier
};

class LightningDrawModuleTemplate : public CategoryModuleTemplate<6>, public LightningDrawModuleInfo {
public:
	LightningDrawModuleTemplate();
	LightningDrawModuleTemplate(const LightningDrawModuleTemplate &that);
	virtual void writeINI(File &file, unsigned int indent) const;
	void parse(INI *ini);
	LightningDrawModuleTemplate &operator=(const LightningDrawModuleTemplate &that);
};

class StreakDrawModuleTemplate : public CategoryModuleTemplate<6>, public StreakDrawModuleInfo {
public:
	StreakDrawModuleTemplate();
	StreakDrawModuleTemplate(const StreakDrawModuleTemplate &that);
	void parse(INI *ini);
};

class RenderObjectDrawModuleTemplate : public CategoryModuleTemplate<6>, public RenderObjectDrawModuleInfo {
public:
	virtual void writeINI(File &file, unsigned int indent) const;
	void parse(INI *ini);
};

class GpuDrawModuleTemplate : public CategoryModuleTemplate<6>, public GpuDrawModuleInfo {
public:
	virtual void writeINI(File &file, unsigned int indent) const;
	void parse(INI *ini);
};

class QuadDrawModuleTemplate : public CategoryModuleTemplate<6> {
public:
	void parse(INI *ini);
};

class ButterflyDrawModuleTemplate : public CategoryModuleTemplate<6> {
public:
	void parse(INI *ini);
};

} // namespace FXParticleSystem

typedef char RenderObjectDrawModuleInfoShader3Offset[(offsetof(FXParticleSystem::RenderObjectDrawModuleInfo, m_shader3) == 0x3C) ? 1 : -1];
typedef char GpuDrawModuleInfoScaleOffset[(offsetof(FXParticleSystem::GpuDrawModuleInfo, m_scale) == 0x10) ? 1 : -1];

#endif // BFME2_FXPARTICLESYSTEM_MODULEINFOS_H
