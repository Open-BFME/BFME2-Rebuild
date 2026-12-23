// FXParticleSystem/TerrainFireEmissionInfo.h: the parsed values for the
// terrain-fire emission volume of BFME 2's particle system.
//
// The hollow flag belongs to the emission volume base; the three random
// offsets and the cell emission chance declared below are this class's
// own parsed values. The module template's field table names them
// Xoffset, Yoffset and Zoffset for the random variables and
// CellEmissionChance for the real, in declaration order.
//
// Virtual table, slot by slot: the deleting destructor (slot 0) runs the
// scalar destructor and frees the object when asked, LoadPostProcess
// (slot 1) does nothing, GetSnapshotName (slot 2) returns the inherited
// base snapshot name, and DoXfer (slot 3) does nothing. Slots 1 to 3 are
// inherited unchanged from the base, so they are not redeclared here.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_TERRAINFIREEMISSIONINFO_H
#define BFME2_FXPARTICLESYSTEM_TERRAINFIREEMISSIONINFO_H

#include "Common/RandomValue.h"
#include "GameClient/FXParticleSystem/EmissionVolumeInfo.h"

namespace FXParticleSystem {

class TerrainFireEmissionInfo : public EmissionVolumeInfo
{
public:
	TerrainFireEmissionInfo();
	TerrainFireEmissionInfo(const TerrainFireEmissionInfo &other);
	TerrainFireEmissionInfo &operator=(const TerrainFireEmissionInfo &other);
	virtual ~TerrainFireEmissionInfo();

	GameClientRandomVariable m_xoffset;
	GameClientRandomVariable m_yoffset;
	GameClientRandomVariable m_zoffset;
	float m_cellEmissionChance;
};

typedef char TerrainFireEmissionInfoSize[(sizeof(TerrainFireEmissionInfo) == 48) ? 1 : -1];

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_TERRAINFIREEMISSIONINFO_H
