// CylinderEmissionVolumeModuleTemplate: category 5 module template holding the
// parsed cylinder emission volume values. Two vtable pointers, then the info base.
#pragma once
#include <stddef.h>
#include "Draft/FXParticleSystem/EmissionVolumeInfo.h"
#include "Common/Coord3D.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocity.h"

class File;
class INI;
class Xfer;

namespace FXParticleSystem {
#pragma pack(push,4) // natural member alignment confirmed by retail offsets
class CylinderEmissionVolumeInfo : public EmissionVolumeInfo {
public:
  CylinderEmissionVolumeInfo() : m_radius(0.0f), m_radiusRate(0.0f), m_length(0.0f) { m_offset.x = 0.0f; m_offset.y = 0.0f; m_offset.z = 0.0f; }
  CylinderEmissionVolumeInfo(const CylinderEmissionVolumeInfo &other) throw();
  CylinderEmissionVolumeInfo &operator=(const CylinderEmissionVolumeInfo &other);

  virtual ~CylinderEmissionVolumeInfo(); // slot=0x0 target=0x003A69B4 mangled=??_ECylinderEmissionVolumeInfo@FXParticleSystem@@UAEPAXI@Z
  virtual void vfunc_0x04(); // slot=0x4 target=0x000B3FD0 mangled=??1Region2D@@QAE@XZ
  virtual char const * GetSnapshotName(void); // slot=0x8 target=0x001F354A mangled=?GetSnapshotName@EmissionVolumeInfo@FXParticleSystem@@UAEPBDXZ
  virtual void DoXfer(Xfer &); // slot=0xC target=0x0047A69C mangled=?DoXfer@EmissionVelocityInfo@FXParticleSystem@@UAEXAAVXfer@@@Z
  float m_radius;
  float m_radiusRate;
  float m_length;
  Coord3D m_offset;
};
#pragma pack(pop)

class CylinderEmissionVolumeModuleTemplate : public CategoryModuleTemplate<5>, public CylinderEmissionVolumeInfo {
public:
	CylinderEmissionVolumeModuleTemplate();
	CylinderEmissionVolumeModuleTemplate(const CylinderEmissionVolumeModuleTemplate &that);
	CylinderEmissionVolumeModuleTemplate &operator=(const CylinderEmissionVolumeModuleTemplate &that);

	virtual void writeINI(File &file, unsigned int indent) const;
	void parse(INI *ini);
};

} // namespace FXParticleSystem
