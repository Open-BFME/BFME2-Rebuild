// FXParticleSystem/SphereEmissionVolumeModule.h: the sphere-shaped emission volume
// module of BFME 2's particle system.
//
// Retail facts (game.dat 1.06):
// - xfer (table slot +0x0C) calls Xfer::Version1, then transfers a bool at +0x20
//   and a Real at +0x24.
// - Slot +0x10 draws two debug circles of the radius around a position, one at
//   half a radius below it and one at half a radius above it; slot +0x1C returns
//   a random position in or on the sphere.
// - The member names are Zero Hour's (ParticleSystem's sphere emission volume).
// - The data ahead of +0x20 and the other table slots are not recovered, so they
//   keep slot and offset names.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEMODULE_H
#define BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEMODULE_H

#include "Common/Coord3D.h"

class Xfer;

namespace FXParticleSystem {

class SphereEmissionVolumeModule {
public:
	virtual void slot0();
	virtual void slot1();
	virtual void slot2();

protected:
	virtual void xfer(Xfer *xfer);

public:
	virtual void debugDraw(Coord3D position);
	virtual void slot5();
	virtual void slot6();
	virtual Coord3D getPosition(Real, Real, Real, Real);

private:
	unsigned char m_unrecovered04[0x1C];
	bool m_isHollow;		// +0x20
	Real m_radius;			// +0x24
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEMODULE_H
