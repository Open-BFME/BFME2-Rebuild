// ParticleSys.h: SAGE particle system manager and its intrusive handle.
// Target facts: destroyParticleSystemByID 0x001F5B79,
// findTemplate 0x001F90DA, createParticleSystem 0x001F5A6A and
// findParticleSystemByID 0x001F5B0A. Creation and lookup return a twelve-byte
// handle by value (hidden return pointer first), not ParticleSystem*. The
// handle zeroes its three words in its inline default constructor, unlinks at
// 0x0004CBC0 from an inline destructor that tests +0, and copies through
// assignment 0x0004CC3D. ParticleSystem's ID sits at +0xA8 and setPosition is
// the out-of-line 0x001F3899.
#pragma once
#ifndef BFME2_PARTICLESYS_H
#define BFME2_PARTICLESYS_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/Coord3D.h"
#include "Common/AsciiString.h"
#include "Common/StlHashMap.h"
#include "Common/StlList.h"
#include "Common/STLTypedefs.h"
#include "Common/RTSEqualTo.h"
#include "Common/SubsystemInterface.h"
#include "Common/Snapshot.h"
#include "GameClient/FXParticleSystem.h"
#include "WWMath/Matrix3D.h"

struct IDirect3DVertexDeclaration9;
struct RGBColor;
class DX8IndexBufferClass;
class Vector2;
class Xfer;
class Drawable;
class Object;
class RenderInfoClass;
class ParticleSystemTemplate;
class ParticleSystemManager;
class ParticleSystemHandle;

namespace FXParticleSystem {
class CPUParticle;
struct ColorKeyframe;
struct AlphaKeyframe;
class StorageModule;
class ColorModule;
class AlphaModule;
class UpdateModule;
class PhysicsModule;
class EmissionVelocityModule;
class EmissionVolumeModule;
class DrawModule;
class WindModule;
}

class ParticleSystem;
ParticleSystem *Make001FCBD7();

class ParticleSystemHandle
{
public:
	ParticleSystemHandle() throw() : m_system(0), m_previous(0), m_next(0) {}
	ParticleSystemHandle(const ParticleSystemHandle &that) throw();
	~ParticleSystemHandle() throw() { if (m_system) unlink(); }
	ParticleSystemHandle &operator=(const ParticleSystemHandle &that) throw();

	void attach() throw();
	void unlink() throw();
	void unlinkAndClear() throw();

	operator bool() const { return m_system != 0; }
	ParticleSystem *operator->() const { if (!m_system) return Make001FCBD7(); return m_system; }

	ParticleSystem *m_system;
	ParticleSystemHandle *m_previous;
	ParticleSystemHandle *m_next;
};
typedef char ParticleSystemHandleSize[(sizeof(ParticleSystemHandle) == 0xC) ? 1 : -1];

class ParticleSystem
{
public:
	ParticleSystem(const FXParticleSystem::ParticleSystemTemplate *sysTemplate, ParticleSystemID id, Bool createSlaves);
	virtual ~ParticleSystem();

protected:
	virtual void loadPostProcess();

public:
	virtual const char *GetSnapshotName();
	virtual void DoXfer(Xfer &xfer);
	virtual Bool update(Int localPlayerIndex);

	void setPosition(const Coord3D *pos);
	void setLocalTransform(const Matrix3D *matrix);
	void setLifetimeRange(Real minimum, Real maximum);
	void attachToDrawable(const Drawable *drawable);
	void attachToObject(const Object *object);
	void rotateLocalTransformX(Real x);
	void rotateLocalTransformY(Real y);
	void rotateLocalTransformZ(Real z);
	void start();
	void setSaveable(Bool saveable);
	void setPaused(Bool paused);
	void setTintColor(UnsignedInt color);
	void setControlParticle(FXParticleSystem::CPUParticle *particle);
	Bool updateStorageAndLifetime();
	void emitBurst(const Coord3D *pos, Int priority, Bool isIdentity, const Matrix3D *transform);
	Vector3 getEmissionPosition(UnsignedInt particleIndex, UnsignedInt particleCount);
	void stop();
	void destroy();
	void setVelocityMultiplier(const Coord3D *coeff) { m_velocityMultiplier = *coeff; }
	void setBurstCountMultiplier(Real value) { m_burstCountMultiplier = value; }
	Vector2 getStartSizeRange() const { return Vector2(m_startSize.m_low, m_startSize.m_high); }

	Real getGravity();
	const Coord3D *getDriftVelocity() const;
	Vector2 getVelocityDampingRange();
	void getSizeRateRange(Vector2 *out);
	void getSizeRateDampingRange(Vector2 *out);
	void getAngleXYRange(Vector2 *out);
	void getAngularRateXYRange(Vector2 *out);
	void getAngularDampingXYRange(Vector2 *out);
	void getAngleZRange(Vector2 *out);
	void getAngularRateZRange(Vector2 *out);
	void getAngularDampingZRange(Vector2 *out);
	void getTextureLayout(Real *out);
	void getColorScaleRange(Vector2 *out);
	const FXParticleSystem::ColorKeyframe *getColorKeys() const;
	const FXParticleSystem::AlphaKeyframe *getAlphaKeys() const;
	Real getWindAngleChange();
	Int getWindMotion();
	Real getWindStrength();
	Real getWindAngleChangeMin();
	Real getEmissionVolumeSize();
	Int get() const;

public:
	Bool m_isOneShot;
	Int m_shaderType;
	Int m_particleType;
	AsciiString m_particleTypeName;
	GameClientRandomVariable m_lifetime;
	UnsignedInt m_systemLifetime;
	UnsignedInt m_sortLevel;
	GameClientRandomVariable m_startSize;
	GameClientRandomVariable m_startSizeRate;
	UnsignedInt m_unk0x40;
	GameClientRandomVariable m_burstDelay;
	GameClientRandomVariable m_burstCount;
	GameClientRandomVariable m_initialDelay;
	AsciiString m_slaveSystemName;
	Coord3D m_slavePosOffset;
	AsciiString m_attachedSystemName;
	Int m_priority;
	Bool m_isGroundAligned;
	Bool m_isEmitAboveGroundOnly;
	Bool m_isParticleUpTowardsEmitter;
	Bool m_useMaximumHeight;
	Bool m_shroudEmitter;
	Bool m_unk0x85;
	Region2D m_uv;
	UnsignedInt m_unk0x98;
	ParticleSystemHandle *m_firstHandle;
	ParticleSystemHandle *m_lastHandle;
	FXParticleSystem::StorageModule *m_storageModule;
	ParticleSystemID m_systemID;
	Real m_cost;
	DrawableID m_attachedToDrawableID;
	ObjectID m_attachedToObjectID;
	AsciiString m_attachedToBoneName;
	Matrix3D m_localTransform;
	Matrix3D m_transform;
	UnsignedInt m_burstDelayLeft;
	UnsignedInt m_delayLeft;
	UnsignedInt m_startTimestamp;
	UnsignedInt m_systemLifetimeLeft;
	UnsignedInt m_personality;
	Coord3D m_velocityMultiplier;
	Real m_burstCountMultiplier;
	Real m_sizeMultiplier;
	Coord3D m_pos;
	Coord3D m_lastPos;
	ParticleSystemHandle m_slaveSystem;
	ParticleSystemID m_slaveSystemID;
	ParticleSystemHandle m_masterSystem;
	ParticleSystemID m_masterSystemID;
	Real m_unk0x17C;
	Real m_accumulatedSizeBonus;
	Real m_unk0x184;
	Coord3D m_unk0x188;
	Bool m_unk0x194;
	const FXParticleSystem::ParticleSystemTemplate *m_template;
	FXParticleSystem::CPUParticle *m_controlParticle;
	Bool m_isLocalIdentity;
	Bool m_isIdentity;
	Bool m_isForever;
	Bool m_isStopped;
	Bool m_isDestroyed;
	Bool m_isFirstPos;
	Bool m_isPaused;
	Bool m_isSaveable;
	Bool m_skipParentXfrm;
	FXParticleSystem::ParticleSystemModules m_modules;
};
typedef char ParticleSystemSize[(sizeof(ParticleSystem) == 0x1DC) ? 1 : -1];
typedef char ParticleSystemSizeBonusOffset[(offsetof(ParticleSystem, m_accumulatedSizeBonus) == 0x180) ? 1 : -1];

class ParticleSystemManager : public SubsystemInterface, public Snapshot
{
public:
	typedef _STL::hash_map<AsciiString, ParticleSystemTemplate *, rts::hash<AsciiString>,
		rts::equal_to<AsciiString> > TemplateMap;

	ParticleSystemManager();
	virtual ~ParticleSystemManager();

	virtual void init();
	virtual void reset();
	virtual void update();

	virtual Int vslot14() = 0;
	virtual void vslot15(Int value);
	virtual void render(RenderInfoClass &rinfo) = 0;
	virtual void vslot17(RenderInfoClass &rinfo) = 0;
	virtual void markDirty() = 0;
	virtual void rva001F9F66();

	ParticleSystemTemplate *findTemplate(const AsciiString &name) const;
	ParticleSystemTemplate *findTemplate(const AsciiString &name, Int unused) const;	// 0x001F9343: ignores the second argument
	ParticleSystemHandle createParticleSystem(const ParticleSystemTemplate *sysTemplate, Bool createSlaves = true);
	ParticleSystemHandle findParticleSystemByID(ParticleSystemID id);
	ParticleSystemHandle getCurrentRenderSystem() const throw();
	int rva001F5AA4(const ParticleSystemTemplate *, const Object *, Bool);
	void destroyParticleSystemByID(ParticleSystemID id);
	void destroyAttachedSystems(Object *obj);

protected:
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

public:
	unsigned char m_unk0x10[0x38];
	Int m_lastSystemID;
	_STL::list<ParticleSystemHandle> m_systems;
	Int m_totalParticleCount;
	Int m_unk0x54;
	Int m_totalSystemCount;
	Int m_unk0x5C;
	Real m_totalSystemCost;
	Int m_unk0x64;
	ParticleSystemHandle m_currentRenderSystem;
	Int m_unk0x74;
	IDirect3DVertexDeclaration9 *m_vertexDeclaration;
	DX8IndexBufferClass *m_indexBuffer;
	unsigned char m_unk0x80[8];
	TemplateMap m_templateMap;
};

typedef char ParticleSystemManagerTemplateMapOffset[(offsetof(ParticleSystemManager, m_templateMap) == 0x88) ? 1 : -1];

extern ParticleSystemManager *TheParticleSystemManager;

// Transfers a particle system id through the Int overload (0x0030600A).
void XferParticleSystemID(Xfer *xfer, Int *value);

#endif
