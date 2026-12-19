// DefaultAlphaModuleInfo.h: FXParticleSystem alpha keyframe module info.
#pragma once

#include "Common/RandomValue.h"

class Xfer;

namespace FXParticleSystem {

// Virtual-slot behavior in retail: the destructor slot runs the vector
// deleting destructor for this class; the LoadPostProcess slot is empty;
// GetSnapshotName returns the class snapshot name; DoXfer transfers the
// version and each keyframe's random alpha and time.
class DefaultAlphaModuleInfo {
public:
	struct Keyframe {
		Keyframe() : time(0) { alpha.setRange(0.0f, 0.0f, GameClientRandomVariable::UNIFORM); }
		GameClientRandomVariable alpha;
		unsigned int time;
	};

	DefaultAlphaModuleInfo &operator=(const DefaultAlphaModuleInfo &);
	virtual ~DefaultAlphaModuleInfo();
	virtual void LoadPostProcess();
	virtual char const * GetSnapshotName(void);
	virtual void DoXfer(Xfer &);

	Keyframe m_keyframes[8];
};

typedef char DefaultAlphaModuleInfoSize[(sizeof(DefaultAlphaModuleInfo) == 132) ? 1 : -1];

} // namespace FXParticleSystem
