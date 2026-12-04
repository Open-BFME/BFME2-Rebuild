// FXPSEmitterLineVolumeModule.h: the line emission volume of the FX particle system.
#pragma once
#ifndef BFME2_FXPSEMITTERLINEVOLUMEMODULE_H
#define BFME2_FXPSEMITTERLINEVOLUMEMODULE_H

#include "Common/Coord3DBase.h"

class Xfer;
class Coord3D;

// The emission position getPosition returns.
struct Coord3D0055CDEC
{
	Coord3D0055CDEC(Real ax, Real ay, Real az) : x(ax), y(ay), z(az) {}

	Real x;
	Real y;
	Real z;
};

// The line emission volume: particles start at a random point on the segment
// from m_start to m_end.
class FXPSEmitterLineVolumeModule
{
public:
	virtual ~FXPSEmitterLineVolumeModule();

	void xfer(Xfer *xfer);
	void debugDraw(Coord3D position);
	Coord3D0055CDEC getPosition(UnsignedInt, UnsignedInt, UnsignedInt, UnsignedInt);

private:
	UnsignedInt m_baseState[7];	// emission volume module base fields, not yet identified
	Bool m_isHollow;
	Coord3DBase m_start;
	Coord3DBase m_end;
};

#endif
