// FXParticleSystem/BoxEmissionVolumeModule.h: the box-shaped emission volume
// module of BFME 2's particle system.
//
// Retail facts (game.dat 1.06):
// - xfer (table slot +0x0C) calls Xfer::Version1, then transfers a bool at +0x20
//   and a Coord3D at +0x24.
// - Slot +0x10 draws the twelve-corner box lines around a position through the
//   tactical view; slot +0x1C returns a random position in or on the box.
// - The member names are Zero Hour's (ParticleSystem's box emission volume).
// - The data ahead of +0x20 and the other table slots are not recovered, so they
//   keep slot and offset names.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_BOXEMISSIONVOLUMEMODULE_H
#define BFME2_FXPARTICLESYSTEM_BOXEMISSIONVOLUMEMODULE_H

#include "Common/Coord3D.h"

class Xfer;

namespace FXParticleSystem {

class BoxEmissionVolumeModule {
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
	Coord3D m_halfSize;		// +0x24
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_BOXEMISSIONVOLUMEMODULE_H
