#pragma once

#include "GameClient/FXParticleSystem/EmissionVelocityModule.h"

namespace FXParticleSystem {

class OrthoEmissionVelocityModule : public Snapshot {
public:
	virtual Coord3D getVelocity(int particleIndex, int particleCount);

protected:
	virtual void xfer(Xfer *xfer);

	unsigned char m_unknown04[24];
	GameClientRandomVariable m_x;
	GameClientRandomVariable m_y;
	GameClientRandomVariable m_z;
};

}
