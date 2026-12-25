// FXParticleSystem.h: BFME 2's own particle system (namespace FXParticleSystem).
//
// Scope: a namespace, not a class. Retail's export table spells every member
// `...@FXParticleSystem@@` with the namespace as the outermost scope and no class
// key, e.g. `?getFirst@?$CategoryModuleClass@$00@FXParticleSystem@@SAPBV12@XZ`
// = public: static CategoryModuleClass<1> const *FXParticleSystem::CategoryModuleClass<1>::getFirst(void).
//
// This header is being recovered family by family (agent fx1). Evidence is
// retail game.dat 1.06 only: the export table (exact decorated names), vtables,
// constructor stores and the bytes. The BFME 1 rebuild's
// fx_particle_system_category.h was read as a lead for the shape; where it
// differs from BFME 2's exports (member names, destructor virtuality, base
// access), the exports win.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_H
#define BFME2_FXPARTICLESYSTEM_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/Coord3D.h"
#include "Common/RGBColor.h"
#include "Common/Region2D.h"
#include "Common/RandomValue.h"
#include "WWMath/Vector2.h"
#include "WWMath/Vector3.h"

class File;
class INI;
class Xfer;
template <class T> class TrackingPtr;

// The INI name tables of the particle enums (Zero Hour ParticleSys.cpp).
extern const char *ParticleShaderTypeNames[];
extern const char *ParticleTypeNames[];
extern const char *ParticlePriorityNames[];

// The particle enum and random-variable transfers (xferhelp.cpp).
void XferParticleType(Xfer *xfer, Int *value);
void XferParticlePriorityType(Xfer *xfer, Int *value);
void XferParticleShaderType(Xfer *xfer, Int *value);
Xfer &xferRandomVariable(Xfer &xfer, GameClientRandomVariable &variable);

namespace FXParticleSystem {

class ParticleSystem;
template <int Category> class CategoryModule;
template <int Category> class CategoryModuleClass;
template <int Category> class CategoryModuleTemplate;

// CategoryModuleClassBase<Category, HasDefault>
// Retail: the HasDefault = 1 form (categories 0..7) keeps the category's default
// module class. Its constructor is protected (`IAE`) and stores the module into
// s_default when asked (0x001F4363 for <1,1>: `cmp [esp+8],0; je; mov s_default,
// [esp+4]; ret 8`); getDefault is a static returning *s_default (0x001F435D).
// s_default is `private: static CategoryModuleClass<N> const *` (`0PBV...@B`).
template <int Category, int HasDefault = 1>
class CategoryModuleClassBase {
public:
	static const CategoryModuleClass<Category> &getDefault() { return *s_default; }

protected:
	CategoryModuleClassBase(const CategoryModuleClass<Category> &module, bool isDefault)
	{
		if (isDefault) {
			s_default = &module;
		}
	}

private:
	static const CategoryModuleClass<Category> *s_default;
};

template <int Category, int HasDefault>
const CategoryModuleClass<Category> *CategoryModuleClassBase<Category, HasDefault>::s_default;

// The HasDefault = 0 form (category 8 only): no default, and its constructor is
// public (`??0?$CategoryModuleClassBase@$07$0A@@FXParticleSystem@@QAE@...` =
// `mov eax,ecx; ret 8` at 0x001F446C).
template <int Category>
class CategoryModuleClassBase<Category, 0> {
public:
	CategoryModuleClassBase(const CategoryModuleClass<Category> &, bool) {}
};

// CategoryModuleClass<Category>: one registered module class of a category, kept
// in a singly linked list per category.
// Layout from the constructor 0x003A86DE (<1>): vptr +0, m_key +4, m_name +8,
// m_next +0xC; the constructor runs the base constructor inline (the s_default
// store), then links itself at the head of s_first.
// Vtable 0x0086FFFC (shared by all nine categories): two slots, both __purecall.
// The concrete classes fill them with createTemplate(INI *) const (slot 0) and
// createTemplate() const (slot 1) (ConcreteModuleClass<Box...> vtable 0x0081BEE8);
// MSVC 7.1 lays out same-name overloads in reverse declaration order.
// The destructor is protected and not virtual (`??1...@IAE@XZ`, 0x0057C03B: it
// only resets the vptr).
// Category 8 alone derives from the HasDefault = 0 form (retail exports
// CategoryModuleClassBase<8,0> and CategoryModuleClassBase<0..7,1>, nothing else).
template <int Category>
class CategoryModuleClass : public CategoryModuleClassBase<Category, Category != 8> {
public:
	const char *getKey() const { return m_key; }
	const char *getName() const { return m_name; }
	const CategoryModuleClass *getNext() const { return m_next; }

	static const CategoryModuleClass *getFirst() { return s_first; }

	virtual CategoryModuleTemplate<Category> *createTemplate() const = 0;
	virtual CategoryModuleTemplate<Category> *createTemplate(INI *ini) const = 0;

protected:
	CategoryModuleClass(bool isDefault, const char *key, const char *name)
		: CategoryModuleClassBase<Category, Category != 8>(*this, isDefault), m_key(key), m_name(name), m_next(s_first)
	{
		s_first = this;
	}
	~CategoryModuleClass() {}

private:
	const char *m_key;
	const char *m_name;
	const CategoryModuleClass *m_next;

	static const CategoryModuleClass *s_first;
};

template <int Category>
const CategoryModuleClass<Category> *CategoryModuleClass<Category>::s_first;

// ParticleSystemInfo: the data half of a particle system template. Layout
// from its constructor, DoXfer and the template parse table (Zero Hour's
// ParticleSystemInfo supplies the names). Its vtable holds the deleting
// destructor, LoadPostProcess, GetSnapshotName and DoXfer.
class ParticleSystemInfo
{
public:
	ParticleSystemInfo();
	virtual ~ParticleSystemInfo();
	virtual void LoadPostProcess();
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);

	Bool m_isOneShot;									// 0x04
	Int m_shaderType;									// 0x08 (ParticleShaderTypeNames)
	Int m_particleType;									// 0x0C (ParticleTypeNames)
	AsciiString m_particleTypeName;						// 0x10
	GameClientRandomVariable m_lifetime;				// 0x14
	UnsignedInt m_systemLifetime;						// 0x20
	UnsignedInt m_sortLevel;							// 0x24
	GameClientRandomVariable m_startSize;				// 0x28
	GameClientRandomVariable m_startSizeRate;			// 0x34
	UnsignedInt m_unk0x40;								// 0x40 (transferred from version 2)
	GameClientRandomVariable m_burstDelay;				// 0x44
	GameClientRandomVariable m_burstCount;				// 0x50
	GameClientRandomVariable m_initialDelay;			// 0x5C
	AsciiString m_slaveSystemName;						// 0x68
	Coord3D m_slavePosOffset;							// 0x6C
	AsciiString m_attachedSystemName;					// 0x78
	Int m_priority;										// 0x7C (ParticlePriorityNames)
	Bool m_isGroundAligned;								// 0x80
	Bool m_isEmitAboveGroundOnly;						// 0x81
	Bool m_isParticleUpTowardsEmitter;					// 0x82
	Bool m_useMaximumHeight;							// 0x83
	Bool m_shroudEmitter;								// 0x84
	Bool m_unk0x85;										// 0x85 (copied by the implicit assignment only)
	Region2D m_uv;										// 0x88
	UnsignedInt m_unk0x98;								// 0x98 (four raw bytes from version 2)
};
// SIZE 0x9C

// ParticleSystemTemplateTail: the 0x30-byte member at the end of a template.
// Its constructors, destructor and assignment are out of line.
class ParticleSystemTemplateTail
{
public:
	ParticleSystemTemplateTail();
	ParticleSystemTemplateTail(const ParticleSystemTemplateTail &that);
	~ParticleSystemTemplateTail();
	ParticleSystemTemplateTail &operator=(const ParticleSystemTemplateTail &that);

	CategoryModuleTemplate<0> *m_unk0x00;
	CategoryModuleTemplate<1> *m_unk0x04;
	CategoryModuleTemplate<2> *m_unk0x08;
	CategoryModuleTemplate<3> *m_unk0x0C;
	CategoryModuleTemplate<4> *m_unk0x10;
	CategoryModuleTemplate<5> *m_unk0x14;
	CategoryModuleTemplate<6> *m_unk0x18;
	CategoryModuleTemplate<7> *m_unk0x1C;
	UnsignedByte m_unk0x20[0x10];
};

// ParticleSystemTemplate: a named ParticleSystemInfo. Its constructors copy
// the name to +0x9C and clear the cached slave template at +0xA0;
// setSlaveSystemName clears that cache too.
class ParticleSystemTemplate : public ParticleSystemInfo
{
public:
	ParticleSystemTemplate(const AsciiString &name);
	virtual ~ParticleSystemTemplate();
	ParticleSystemTemplate &operator=(const ParticleSystemTemplate &that);

	static void parse(INI *ini, void *instance, void *store, const void *userData);
	void setSlaveSystemName(const AsciiString &name);
	void setUV(const Region2D *uv);
	void writeINI(File &file, unsigned int indent) const;

	CategoryModule<0> *createColorModule(TrackingPtr<ParticleSystem> &system) const;
	CategoryModule<1> *createAlphaModule(TrackingPtr<ParticleSystem> &system) const;
	CategoryModule<2> *createUpdateModule(TrackingPtr<ParticleSystem> &system) const;
	CategoryModule<3> *createPhysicsModule(TrackingPtr<ParticleSystem> &system) const;
	CategoryModule<4> *createEmissionVelocityModule(TrackingPtr<ParticleSystem> &system) const;
	CategoryModule<5> *createEmissionVolumeModule(TrackingPtr<ParticleSystem> &system) const;
	CategoryModule<6> *createDrawModule(TrackingPtr<ParticleSystem> &system) const;
	CategoryModule<7> *createWindModule(TrackingPtr<ParticleSystem> &system) const;

	AsciiString m_name;									// 0x9C
	ParticleSystemTemplate *m_slaveTemplate;			// 0xA0
	ParticleSystemTemplateTail m_tail;					// 0xA4
};
// SIZE 0xD4
typedef char ParticleSystemInfoSize[(sizeof(ParticleSystemInfo) == 0x9C) ? 1 : -1];
typedef char ParticleSystemTemplateSize[(sizeof(ParticleSystemTemplate) == 0xD4) ? 1 : -1];

struct ColorKeyframe
{
	RGBColor m_color;
	UnsignedInt m_frame;
};
typedef char ColorKeyframeSize[(sizeof(ColorKeyframe) == 0x10) ? 1 : -1];

struct AlphaKeyframe
{
	GameClientRandomVariable m_alpha;
	UnsignedInt m_frame;
};
typedef char AlphaKeyframeSize[(sizeof(AlphaKeyframe) == 0x10) ? 1 : -1];

class StorageModule
{
public:
	virtual ~StorageModule() {}
	virtual void vslot1() = 0;
	virtual void vslot2() = 0;
	virtual void vslot3() = 0;
	virtual void vslot4() = 0;
	virtual void vslot5() = 0;
	virtual void vslot6() = 0;
	virtual Int getParticleCount() const = 0;
	virtual void vslot8() = 0;
	virtual void addParticles(Int priority, Int count) = 0;
	virtual void updateParticles() = 0;
};

class ColorModule
{
public:
	virtual ~ColorModule() {}
	virtual void vslot1() = 0;
	virtual void vslot2() = 0;
	virtual void vslot3() = 0;
	virtual void vslot4() = 0;
	virtual const ColorKeyframe *getColorKeys() const = 0;
	virtual Vector2 getColorScaleRange() const = 0;
};

class AlphaModule
{
public:
	virtual ~AlphaModule() {}
	virtual void vslot1() = 0;
	virtual void vslot2() = 0;
	virtual void vslot3() = 0;
	virtual const AlphaKeyframe *getAlphaKeys() const = 0;
};

class UpdateModule
{
public:
	virtual ~UpdateModule() {}
	virtual void vslot1() = 0;
	virtual void vslot2() = 0;
	virtual void vslot3() = 0;
	virtual const GameClientRandomVariable &getSizeRate() const = 0;
	virtual const GameClientRandomVariable &getSizeRateDamping() const = 0;
	virtual const GameClientRandomVariable &getAngleXY() const = 0;
	virtual const GameClientRandomVariable &getAngularRateXY() const = 0;
	virtual const GameClientRandomVariable &getAngularDampingXY() const = 0;
	virtual const GameClientRandomVariable &getAngleZ() const = 0;
	virtual const GameClientRandomVariable &getAngularRateZ() const = 0;
	virtual const GameClientRandomVariable &getAngularDampingZ() const = 0;
};

class PhysicsModule
{
public:
	virtual ~PhysicsModule() {}
	virtual void vslot1() = 0;
	virtual void vslot2() = 0;
	virtual void vslot3() = 0;
	virtual Real getGravity() const = 0;
	virtual const Coord3D *getDriftVelocity() const = 0;
	virtual Vector2 getVelocityDampingRange() const = 0;
};

class EmissionVelocityModule;

class EmissionVolumeModule
{
public:
	virtual ~EmissionVolumeModule() {}
	virtual void vslot1() = 0;
	virtual void vslot2() = 0;
	virtual void vslot3() = 0;
	virtual void vslot4() = 0;
	virtual void vslot5() = 0;
	virtual Real getSize() const = 0;

	Vector3 computePosition(Real sizeBonus, Real particleScale, UnsignedInt index, UnsignedInt count);
};

class DrawModule
{
public:
	virtual ~DrawModule() {}
	virtual void vslot1() = 0;
	virtual void vslot2() = 0;
	virtual void vslot3() = 0;
	virtual void vslot4() = 0;
	virtual void vslot5() = 0;
	virtual AsciiString getDetailTextureName() const = 0;
	virtual void vslot7() = 0;
	virtual Int getTextureColumns() const = 0;
	virtual Int getTextureRows() const = 0;
};

class WindModule
{
public:
	UnsignedByte m_unk00[0x20];
	Int m_windMotion;
	Real m_strength;
	Real m_unk28;
	Real m_angleChangeMin;
	Real m_angleChange;
};

struct ParticleSystemModules
{
	ColorModule *m_colorModule;
	AlphaModule *m_alphaModule;
	UpdateModule *m_updateModule;
	PhysicsModule *m_physicsModule;
	EmissionVelocityModule *m_emissionVelocityModule;
	EmissionVolumeModule *m_emissionVolumeModule;
	DrawModule *m_drawModule;
	WindModule *m_windModule;
	UnsignedByte m_eventModules[0x10];
};
typedef char ParticleSystemModulesSize[(sizeof(ParticleSystemModules) == 0x30) ? 1 : -1];

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_H
