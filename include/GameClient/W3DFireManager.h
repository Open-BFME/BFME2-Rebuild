// W3DFireManager.h: the W3D fire manager, owning the two fire particle systems.
// Retail: vtable VA 0x00BC8358; reset slot 9 at 0x00098565, update slot 10 at
// 0x00098894, getCellColor slot 15 at 0x00098573.
#pragma once
#ifndef BFME2_W3DFIREMANAGER_H
#define BFME2_W3DFIREMANAGER_H

#include "GameClient/FireManager.h"
#include "GameClient/ParticleSys.h"

// The W3D fire manager: owns the two fire particle systems.
class W3DFireManager : public FireManager
{
public:
	W3DFireManager();
	virtual ~W3DFireManager();

	virtual void reset();
	virtual void update();
	virtual RGBColor getCellColor(Int cellX, Int cellY);

	void destroyParticleSystems();
	Bool createParticleSystems();

protected:
	ParticleSystemHandle m_smallSystem;			// +0x4C
	ParticleSystemHandle m_largeSystem;			// +0x58
	UnsignedInt m_nextScorchFrame;				// +0x64
};
// SIZE 0x68
typedef char W3DFireManagerSize[(sizeof(W3DFireManager) == 0x68) ? 1 : -1];

#endif
