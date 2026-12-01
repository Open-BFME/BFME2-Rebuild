// EmissionVelocityModule.h: the cylindrical and outward emission velocity
// modules of namespace FXParticleSystem.
// Target facts: both module vtables follow Snapshot's four slots with
// getVelocity in slot 4, and both modules keep two client random variables at
// +0x1C and +0x28. The outward template's field table names its two variables
// Speed (+0x0C) and OtherSpeed (+0x18). The state between the vptr and those
// variables is not recovered yet. Member names other than the field tokens, and
// the volume interface's method name, are descriptive. Only the template's
// destructor slot is declared; its later virtual slots are not recovered here.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_EMISSIONVELOCITYMODULE_H
#define BFME2_FXPARTICLESYSTEM_EMISSIONVELOCITYMODULE_H

#include "Common/RandomValue.h"
#include "Common/Snapshot.h"

class INI;

namespace FXParticleSystem {

struct Coord3D
{
	Coord3D() {}
	Coord3D(const Coord3D &other) : x(other.x), y(other.y), z(other.z) {}

	Real x;
	Real y;
	Real z;
};

class EmissionVolumeModuleInterface
{
public:
	virtual Coord3D getOutwardVelocity(const Coord3D *position, Real speed, Real otherSpeed) = 0;
};

class CylindricalEmissionVelocityModule : public Snapshot
{
public:
	virtual Coord3D getVelocity(int particleIndex, int particleCount);

protected:
	virtual void xfer(Xfer *xfer);

	unsigned char m_unknown04[0x18];
	GameClientRandomVariable m_radialSpeed;		// 0x1C
	GameClientRandomVariable m_normalSpeed;		// 0x28
};

class OutwardEmissionVelocityModule : public Snapshot
{
public:
	virtual Coord3D getVelocity(const Coord3D *position, EmissionVolumeModuleInterface *volume);

protected:
	unsigned char m_unknown04[0x18];
	GameClientRandomVariable m_speed;			// 0x1C
	GameClientRandomVariable m_otherSpeed;		// 0x28
};

class OutwardEmissionVelocityModuleTemplate
{
public:
	virtual ~OutwardEmissionVelocityModuleTemplate();

	void parse(INI *ini);

protected:
	unsigned char m_unknown04[0x8];
	GameClientRandomVariable m_speed;			// 0x0C
	GameClientRandomVariable m_otherSpeed;		// 0x18
};

} // namespace FXParticleSystem

#endif
