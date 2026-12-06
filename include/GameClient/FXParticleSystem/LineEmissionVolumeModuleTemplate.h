// FXParticleSystem/LineEmissionVolumeModuleTemplate.h: the template for the
// line-shaped emission volume module of BFME 2's particle system.
//
// Retail facts (game.dat 1.06):
// - The INI field table names IsHollow, a Bool at +0x0C, StartPoint, a Coord3D
//   at +0x10, and EndPoint, a Coord3D at +0x1C.
// - The data between the vtable pointer and +0x0C is not recovered, and only
//   the destructor slot is declared; the later virtual slots are not recovered
//   here.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_LINEEMISSIONVOLUMEMODULETEMPLATE_H
#define BFME2_FXPARTICLESYSTEM_LINEEMISSIONVOLUMEMODULETEMPLATE_H

#include "Common/Coord3D.h"

class INI;

namespace FXParticleSystem {

class LineEmissionVolumeModuleTemplate
{
public:
	virtual ~LineEmissionVolumeModuleTemplate();

	void parse(INI *ini);

protected:
	unsigned char m_unknown04[0x8];
	bool m_isHollow;
	Coord3D m_startPoint;
	Coord3D m_endPoint;
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_LINEEMISSIONVOLUMEMODULETEMPLATE_H
