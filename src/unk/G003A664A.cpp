// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003A664A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/FXParticleSystem/BoxEmissionVolumeInfo.h"
#include "Draft/FXParticleSystem/SphereEmissionVolumeInfo.h"

// FUNCTION: BFME2 0x003A664A size=31 name=??0BoxEmissionVolumeInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::BoxEmissionVolumeInfo::BoxEmissionVolumeInfo()
{
  m_size.x = 0.0f;
  m_size.y = 0.0f;
  m_size.z = 0.0f;
}
// FUNCTION: BFME2 0x003A6669 size=45 name=??0BoxEmissionVolumeInfo@FXParticleSystem@@QAE@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::BoxEmissionVolumeInfo::BoxEmissionVolumeInfo(const BoxEmissionVolumeInfo &other)
  : EmissionVolumeInfo(other), m_size(other.m_size)
{
}
// FUNCTION: BFME2 0x003A6696 size=28 name=??4BoxEmissionVolumeInfo@FXParticleSystem@@QAEAAV01@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::BoxEmissionVolumeInfo &FXParticleSystem::BoxEmissionVolumeInfo::operator=(const BoxEmissionVolumeInfo &other)
{
  m_isHollow = other.m_isHollow;
  m_size = other.m_size;
  return *this;
}
// FUNCTION: BFME2 0x003A66FD size=59 name=??0BoxEmissionVolumeModuleTemplate@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003A6738 size=64 name=??0BoxEmissionVolumeModuleTemplate@FXParticleSystem@@QAE@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003A6778 size=37 name=??4BoxEmissionVolumeModuleTemplate@FXParticleSystem@@QAEAAV01@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003A67E8 size=21 name=??0SphereEmissionVolumeInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::SphereEmissionVolumeInfo::SphereEmissionVolumeInfo()
{
  m_radius = 0.0f;
}
// FUNCTION: BFME2 0x003A67FD size=33 name=??0SphereEmissionVolumeInfo@FXParticleSystem@@QAE@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003A681E size=21 name=??4SphereEmissionVolumeInfo@FXParticleSystem@@QAEAAV01@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::SphereEmissionVolumeInfo &FXParticleSystem::SphereEmissionVolumeInfo::operator=(const SphereEmissionVolumeInfo &other)
{
  EmissionVolumeInfo::operator=(other);
  m_radius = other.m_radius;
  return *this;
}
// FUNCTION: BFME2 0x003A687E size=49 name=??0SphereEmissionVolumeModuleTemplate@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003A68AF size=64 name=??0SphereEmissionVolumeModuleTemplate@FXParticleSystem@@QAE@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003A68EF size=30 name=??4SphereEmissionVolumeModuleTemplate@FXParticleSystem@@QAEAAV01@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
