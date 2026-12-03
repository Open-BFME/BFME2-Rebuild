// FXParticleSystem/OrthoEmissionVelocity.h: the ortho emission velocity module
// template and the parsed values it holds.
//
// Retail facts (game.dat 1.06):
// - A category module template is a ModuleTemplate with a second vtable pointer
//   for CategoryModuleInfo<Category>, whose single slot is getClass. The export
//   table names both tables of CategoryModuleTemplate<4>.
// - The info classes are a vptr followed by their values; the base copy
//   constructor only stores the vptr and the base destructor is the shared
//   seven-byte vptr restore.
// - The template places the info base after its two vtable pointers.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_ORTHOEMISSIONVELOCITY_H
#define BFME2_FXPARTICLESYSTEM_ORTHOEMISSIONVELOCITY_H

#include "Common/RandomValue.h"
#include "GameClient/FXParticleSystem.h"
#include "GameClient/FXParticleSystem/ModuleTemplate.h"

class File;
class INI;
class Xfer;
template <class T> class TrackingPtr;

namespace FXParticleSystem {

class ParticleSystem;
template <int Category> class CategoryModule;

template <int Category>
class CategoryModuleInfo {
public:
	virtual const CategoryModuleClass<Category> &getClass() const = 0;
};

template <int Category>
class CategoryModuleTemplate : public ModuleTemplate, public CategoryModuleInfo<Category> {
public:
	CategoryModuleTemplate() {}
	CategoryModuleTemplate(const CategoryModuleTemplate &that);
	virtual ~CategoryModuleTemplate();

	virtual CategoryModuleTemplate *clone() const = 0;
	virtual CategoryModule<Category> *createModule(TrackingPtr<ParticleSystem> &system) = 0;
	virtual void writeINI(File &file, unsigned int indent) const = 0;
};

class EmissionVelocityInfo {
public:
	EmissionVelocityInfo() {}
	EmissionVelocityInfo(const EmissionVelocityInfo &that) throw();
	virtual ~EmissionVelocityInfo();
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);
};

class OrthoEmissionVelocityInfo : public EmissionVelocityInfo {
public:
	OrthoEmissionVelocityInfo();
	OrthoEmissionVelocityInfo(const OrthoEmissionVelocityInfo &that);

	GameClientRandomVariable m_x;
	GameClientRandomVariable m_y;
	GameClientRandomVariable m_z;
};

class OrthoEmissionVelocityModuleTemplate : public CategoryModuleTemplate<4>, public OrthoEmissionVelocityInfo {
public:
	OrthoEmissionVelocityModuleTemplate();
	OrthoEmissionVelocityModuleTemplate(const OrthoEmissionVelocityModuleTemplate &that);
	OrthoEmissionVelocityModuleTemplate &operator=(const OrthoEmissionVelocityModuleTemplate &that);

	virtual void writeINI(File &file, unsigned int indent) const;

	void parse(INI *ini);
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_ORTHOEMISSIONVELOCITY_H
