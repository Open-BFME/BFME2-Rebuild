// ModuleInfos.h: FXParticleSystem module descriptions (the *ModuleInfo
// classes) and the lightning draw module template that carries one.
//
// Retail facts (game.dat 1.06):
// - An Info table has four slots: destructor, an empty slot, GetSnapshotName
//   and DoXfer.
// - The Info copy constructor and copy assignments below are declared and
//   written member by member, so that they are defined in retail order. The
//   render object update Info is exported, which gives it the vector deleting
//   destructor (0x003A805A).
// - The export table names a template's tables `6BModuleTemplate@1@@` (offset 0)
//   and `6B?$CategoryModuleInfo@N@1@@` (offset 4, one slot). The Info base sits
//   at offset 8, and the template's copy assignment (0x003A7ECF) assigns only
//   that base.
// - INI field tables give the member names: "OffsetX".."TileTexture" for the
//   lightning draw module, "StartSizeX".."Rotation" for the render object
//   update module. The RotationType spellings are the retail name table.
// - `#include <new>`: the vector deleting destructor calls operator delete[]
//   (0x0002FD80), as for ModuleTemplate.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_MODULEINFOS_H
#define BFME2_FXPARTICLESYSTEM_MODULEINFOS_H

#include <new>
#include "Common/RandomValue.h"
#include "GameClient/FXParticleSystem.h"
#include "GameClient/FXParticleSystem/ModuleTemplate.h"

class File;
class Xfer;
template <class T> class TrackingPtr;

namespace FXParticleSystem {

class ParticleSystem;
template <int Category> class CategoryModule;

template <int Category>
class CategoryModuleInfo {
public:
	~CategoryModuleInfo() {}
	virtual const CategoryModuleClass<Category> &getClass() const = 0;
};

template <int Category>
class CategoryModuleTemplateBase : public ModuleTemplate, public CategoryModuleInfo<Category> {
public:
	virtual CategoryModuleTemplate<Category> *clone() const = 0;
	virtual CategoryModule<Category> *createModule(TrackingPtr<ParticleSystem> &system) = 0;
	virtual void writeINI(File &file, unsigned int indent) const = 0;
};

template <int Category>
class CategoryModuleTemplate : public CategoryModuleTemplateBase<Category> {
};

class LightningDrawModuleInfo {
public:
	LightningDrawModuleInfo();
	virtual ~LightningDrawModuleInfo();
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);
	LightningDrawModuleInfo &operator=(const LightningDrawModuleInfo &that);

	GameClientRandomVariable m_offsetX;
	GameClientRandomVariable m_offsetY;
	GameClientRandomVariable m_offsetZ;
	Real m_multiChance;
	Bool m_tileTexture;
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
	RotationType m_rotation;
};

class LightningDrawModuleTemplate : public CategoryModuleTemplate<6>, public LightningDrawModuleInfo {
public:
	virtual void writeINI(File &file, unsigned int indent) const;
	LightningDrawModuleTemplate &operator=(const LightningDrawModuleTemplate &that);
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_MODULEINFOS_H
