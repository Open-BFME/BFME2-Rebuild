#pragma once
#include <stddef.h>
#include <new>
#include "Common/Coord3D.h"
#include "Common/RandomValue.h"
class Xfer;
namespace FXParticleSystem {
#pragma pack(push,4)
class __declspec(dllexport) DefaultPhysicsModuleInfo {
public:
  DefaultPhysicsModuleInfo();
  DefaultPhysicsModuleInfo(const DefaultPhysicsModuleInfo &);
  DefaultPhysicsModuleInfo &operator=(const DefaultPhysicsModuleInfo &);
  virtual ~DefaultPhysicsModuleInfo();
  virtual void LoadPostProcess();
  virtual char const * GetSnapshotName(void);
  virtual void DoXfer(Xfer &);
  Coord3D m_driftVelocity;
  Real m_gravity;
  GameClientRandomVariable m_velocityDamping;
  Bool m_swirly;
  Bool m_particlesAttachToBone;
};
typedef char DefaultPhysicsModuleInfoSize[(sizeof(DefaultPhysicsModuleInfo) == 36) ? 1 : -1];
typedef char DefaultPhysicsModuleInfoDriftOffset[(offsetof(DefaultPhysicsModuleInfo, m_driftVelocity) == 4) ? 1 : -1];
typedef char DefaultPhysicsModuleInfoGravityOffset[(offsetof(DefaultPhysicsModuleInfo, m_gravity) == 16) ? 1 : -1];
typedef char DefaultPhysicsModuleInfoDampingOffset[(offsetof(DefaultPhysicsModuleInfo, m_velocityDamping) == 20) ? 1 : -1];
typedef char DefaultPhysicsModuleInfoSwirlyOffset[(offsetof(DefaultPhysicsModuleInfo, m_swirly) == 32) ? 1 : -1];
typedef char DefaultPhysicsModuleInfoAttachOffset[(offsetof(DefaultPhysicsModuleInfo, m_particlesAttachToBone) == 33) ? 1 : -1];
#pragma pack(pop)
}
