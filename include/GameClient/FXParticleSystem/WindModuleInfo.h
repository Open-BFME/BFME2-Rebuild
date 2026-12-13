#pragma once
#include <stddef.h>
#include <new>
class Xfer;
namespace FXParticleSystem {
#pragma pack(push,1)
class __declspec(dllexport) WindModuleInfo {
public:
  WindModuleInfo();
  static const float DEFAULT_STRENGTH;
  static const float DEFAULT_FULL_STRENGTH_DIST;
  static const float DEFAULT_ZERO_STRENGTH_DIST;
  static const float DEFAULT_ANGLE_CHANGE;
  static const float DEFAULT_ANGLE_CHANGE_MAX;
  static const float DEFAULT_MOTION_START_ANGLE;
  static const float DEFAULT_MOTION_START_ANGLE_MAX;
  static const float DEFAULT_MOTION_END_ANGLE;
  static const float DEFAULT_MOTION_END_ANGLE_MIN;
  static const float DEFAULT_MOTION_END_ANGLE_MAX;
  WindModuleInfo(const WindModuleInfo &);
  WindModuleInfo &operator=(const WindModuleInfo &);
  virtual ~WindModuleInfo();
  virtual void LoadPostProcess();
  virtual char const * GetSnapshotName(void);
  virtual void DoXfer(Xfer &);
  int m_windMotion;
  float m_reals[13];
  char m_flag;
  char m_pad[3];
  float m_extraA;
  float m_extraB;
};
#pragma pack(pop)
}
