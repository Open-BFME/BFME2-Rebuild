// Shared parsed values for particle emission volumes.
#pragma once

class Xfer;

namespace FXParticleSystem {

class EmissionVolumeInfo {
public:
	EmissionVolumeInfo() : m_isHollow(false) {}
	virtual ~EmissionVolumeInfo();
	virtual void LoadPostProcess();
	virtual char const * GetSnapshotName(void);
	virtual void DoXfer(Xfer &xfer);

	bool m_isHollow;
};

} // namespace FXParticleSystem
