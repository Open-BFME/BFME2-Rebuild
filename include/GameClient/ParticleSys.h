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
#include "WWMath/Matrix3D.h"

class Xfer;
class Drawable;
class Object;
class RenderInfoClass;
class ParticleSystemTemplate;
class ParticleSystemManager;
class ParticleSystem;
ParticleSystem *Make001FCBD7(); // Default object for an empty particle-system handle.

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
	ParticleSystem *operator->() const { return m_system ? m_system : Make001FCBD7(); }

	ParticleSystem *m_system;
	ParticleSystemHandle *m_previous;
	ParticleSystemHandle *m_next;
};

class ParticleSystem
{
public:
	void setPosition(const Coord3D *pos);
	void setLifetimeRange(Real minimum, Real maximum);
	void attachToDrawable(const Drawable *drawable); // 0x001F3C20
	void attachToObject(const Object *object); // 0x001F3C43
	void rotateLocalTransformX(Real x);
	void rotateLocalTransformY(Real y);
	void rotateLocalTransformZ(Real z);
	void start();
	void setSaveable(Bool saveable);
	void stop(); // 0x001F3852
	void destroy(); // 0x001F462C (ledger name; ActiveBody::deleteAllParticleSystems 0x004BE3EF calls it)
	void setVelocityMultiplier(const Coord3D *coeff) { m_velocityMultiplier = *coeff; }
	void setBurstCountMultiplier(Real value) { m_burstCountMultiplier = value; }

	UnsignedByte m_unk0x00[0x9C];
	ParticleSystemHandle *m_firstHandle;					// 0x9C
	ParticleSystemHandle *m_lastHandle;					// 0xA0
	UnsignedByte m_unk0xA4[4];
	ParticleSystemID m_systemID;						// 0xA8
	UnsignedByte m_unk0xAC[4];
	DrawableID m_attachedToDrawableID;					// 0xB0
	ObjectID m_attachedToObjectID;						// 0xB4
	UnsignedByte m_unk0xB8[4];
	Matrix3D m_localTransform;							// 0xBC
	UnsignedByte m_unk0xEC[0x44];
	Coord3D m_velocityMultiplier;						// 0x130
	Real m_burstCountMultiplier;						// 0x13C
	UnsignedByte m_unk0x140[0x1C];
	ParticleSystemHandle m_slaveSystem;					// 0x15C
	UnsignedByte m_unk0x168[0x38];
	Bool m_isLocalIdentity;								// 0x1A0
	UnsignedByte m_unk0x1A1[2];
	Bool m_isStopped;									// 0x1A3
	Bool m_isDestroyed;
};
// SIZE at least 0x1A4

typedef char ParticleSystem_slave_offset[(offsetof(ParticleSystem, m_slaveSystem) == 0x15C) ? 1 : -1];
typedef char ParticleSystem_destroyed_offset[(offsetof(ParticleSystem, m_isDestroyed) == 0x1A4) ? 1 : -1];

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
	int rva001F5AA4(ParticleSystemTemplate *, const Object *, int);
	void destroyParticleSystemByID(ParticleSystemID id);
	void destroyAttachedSystems(Object *obj);

protected:
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

public:
	unsigned char m_unk0x10[0x38];
	Int m_lastSystemID;										// 0x48
	_STL::list<ParticleSystemHandle> m_systems;				// 0x4C
	unsigned char m_unk0x50[0x38];	// The retail template map starts at +0x88.
	TemplateMap m_templateMap;
};

typedef char ParticleSystemManagerTemplateMapOffset[(offsetof(ParticleSystemManager, m_templateMap) == 0x88) ? 1 : -1];

extern ParticleSystemManager *TheParticleSystemManager;

// Transfers a particle system id through the Int overload (0x0030600A).
void XferParticleSystemID(Xfer *xfer, Int *value);

#endif
