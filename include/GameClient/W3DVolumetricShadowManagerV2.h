// W3DVolumetricShadowManagerV2: the stencil volume shadow manager's second-generation renderer state helper.
// Only the members whose bodies are written are declared; the layout is not recovered.
#pragma once
#ifndef BFME2_W3DVOLUMETRICSHADOWMANAGERV2_H
#define BFME2_W3DVOLUMETRICSHADOWMANAGERV2_H

#include "Common/GameType.h"

class W3DVolumetricShadowManagerV2
{
public:
	void InitDeviceForShadowPass(Int invert);
};

#endif
