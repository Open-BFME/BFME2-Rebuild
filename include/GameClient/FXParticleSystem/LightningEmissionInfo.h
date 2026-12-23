// LightningEmissionInfo.h: the parsed values held by the lightning
// emission module template.
//
// Virtual table slots:
// - slot 0: deleting destructor (this class's own override)
// - slot 1: LoadPostProcess (inherited from EmissionVolumeInfo; does nothing)
// - slot 2: GetSnapshotName (inherited from EmissionVolumeInfo; returns the base class name)
// - slot 3: DoXfer (inherited from EmissionVolumeInfo; does nothing)
//
// Field names follow the template's INI tokens.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_LIGHTNINGEMISSIONINFO_H
#define BFME2_FXPARTICLESYSTEM_LIGHTNINGEMISSIONINFO_H

#include "Common/Coord3D.h"
#include "Common/RandomValue.h"
#include "GameClient/FXParticleSystem/EmissionVolumeInfo.h"

namespace FXParticleSystem {

class LightningEmissionInfo : public EmissionVolumeInfo {
public:
	LightningEmissionInfo();
	LightningEmissionInfo(const LightningEmissionInfo &other);
	LightningEmissionInfo &operator=(const LightningEmissionInfo &other);
	virtual ~LightningEmissionInfo();

	Coord3D m_startPoint;
	Coord3D m_endPoint;
	GameClientRandomVariable m_amplitude1;
	GameClientRandomVariable m_frequency1;
	GameClientRandomVariable m_phase1;
	GameClientRandomVariable m_amplitude2;
	GameClientRandomVariable m_frequency2;
	GameClientRandomVariable m_phase2;
	GameClientRandomVariable m_amplitude3;
	GameClientRandomVariable m_frequency3;
	GameClientRandomVariable m_phase3;
};

typedef char LightningEmissionInfoSize[(sizeof(LightningEmissionInfo) == 0x8C) ? 1 : -1];

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_LIGHTNINGEMISSIONINFO_H
