// FXParticleSystem/CylinderEmissionVolumeModuleTemplate.h: the template for the
// cylinder-shaped emission volume module of BFME 2's particle system.
//
// The category template precedes the emission volume info base, which holds
// the hollow flag and then the radius, radius rate, length and offset. The
// info default constructor clears the hollow flag through the base and
// zeroes the radius, radius rate, length and offset.
//
// Virtual tables, slot by slot: in the info class the deleting destructor
// (slot 0) runs the scalar destructor and frees the object when asked,
// LoadPostProcess (slot 1) does nothing, GetSnapshotName (slot 2) returns
// the inherited base snapshot name, and DoXfer (slot 3) does nothing. In
// the module template's primary table the deleting destructor (slot 0)
// likewise runs the scalar destructor and frees the object when asked,
// clone (slot 1) and createModule (slot 2) are pure calls left to the
// concrete subclass, and writeINI (slot 3) is declared below. The category
// table's class accessor slot is also a pure call. Through the info base
// inside the module template, the deleting destructor (slot 0) steps back
// to the complete object before running the primary deleting destructor,
// and the remaining slots keep the inherited behaviour just described.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_CYLINDEREMISSIONVOLUMEMODULETEMPLATE_H
#define BFME2_FXPARTICLESYSTEM_CYLINDEREMISSIONVOLUMEMODULETEMPLATE_H

#include "Common/Coord3D.h"
#include "GameClient/FXParticleSystem/EmissionVolumeInfo.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocity.h"

class File;
class INI;

namespace FXParticleSystem {

class CylinderEmissionVolumeInfo : public EmissionVolumeInfo
{
public:
	CylinderEmissionVolumeInfo() : m_radius(0.0f), m_radiusRate(0.0f), m_length(0.0f) { m_offset.x = 0.0f; m_offset.y = 0.0f; m_offset.z = 0.0f; }
	CylinderEmissionVolumeInfo(const CylinderEmissionVolumeInfo &other) throw();
	CylinderEmissionVolumeInfo &operator=(const CylinderEmissionVolumeInfo &other);
	virtual ~CylinderEmissionVolumeInfo();

	float m_radius;
	float m_radiusRate;
	float m_length;
	Coord3D m_offset;
};

typedef char CylinderEmissionVolumeInfoSize[(sizeof(CylinderEmissionVolumeInfo) == 32) ? 1 : -1];

class CylinderEmissionVolumeModuleTemplate : public CategoryModuleTemplate<5>, public CylinderEmissionVolumeInfo
{
public:
	CylinderEmissionVolumeModuleTemplate();
	CylinderEmissionVolumeModuleTemplate(const CylinderEmissionVolumeModuleTemplate &that);
	CylinderEmissionVolumeModuleTemplate &operator=(const CylinderEmissionVolumeModuleTemplate &that);

	virtual void writeINI(File &file, unsigned int indent) const;

	void parse(INI *ini);
};

typedef char CylinderEmissionVolumeModuleTemplateSize[(sizeof(CylinderEmissionVolumeModuleTemplate) == 40) ? 1 : -1];

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_CYLINDEREMISSIONVOLUMEMODULETEMPLATE_H
