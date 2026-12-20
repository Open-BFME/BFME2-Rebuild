#pragma once
#include <stddef.h>
#include "GameClient/FXParticleSystem/EmissionVolumeInfo.h"
#include "Common/Coord3D.h"

class Xfer;

namespace FXParticleSystem {

#pragma pack(push,4)
class BoxEmissionVolumeInfo : public EmissionVolumeInfo {
public:
	BoxEmissionVolumeInfo();
	BoxEmissionVolumeInfo(const BoxEmissionVolumeInfo &);
	BoxEmissionVolumeInfo &operator=(const BoxEmissionVolumeInfo &);
	virtual ~BoxEmissionVolumeInfo();
	virtual char const * GetSnapshotName(void);
	virtual void DoXfer(Xfer &);
	Coord3D m_size;
};
#pragma pack(pop)

}
