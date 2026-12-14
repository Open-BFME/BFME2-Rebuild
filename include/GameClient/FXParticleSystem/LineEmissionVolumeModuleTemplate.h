// FXParticleSystem/LineEmissionVolumeModuleTemplate.h: the template for the
// line-shaped emission volume module of BFME 2's particle system.
//
// The category template precedes the emission volume info base, which holds
// the hollow flag and the two endpoints.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_LINEEMISSIONVOLUMEMODULETEMPLATE_H
#define BFME2_FXPARTICLESYSTEM_LINEEMISSIONVOLUMEMODULETEMPLATE_H

#include "Common/Coord3D.h"
#include "GameClient/FXParticleSystem/EmissionVolumeInfo.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocity.h"

class INI;

namespace FXParticleSystem {

class LineEmissionVolumeInfo : public EmissionVolumeInfo
{
public:
	LineEmissionVolumeInfo &operator=(const LineEmissionVolumeInfo &that);
	virtual ~LineEmissionVolumeInfo();

	Coord3D m_startPoint;
	Coord3D m_endPoint;
};

class LineEmissionVolumeModuleTemplate : public CategoryModuleTemplate<5>, public LineEmissionVolumeInfo
{
public:
	LineEmissionVolumeModuleTemplate &operator=(const LineEmissionVolumeModuleTemplate &that);
	virtual ~LineEmissionVolumeModuleTemplate();
	virtual void writeINI(File &file, unsigned int indent) const;

	void parse(INI *ini);
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_LINEEMISSIONVOLUMEMODULETEMPLATE_H
