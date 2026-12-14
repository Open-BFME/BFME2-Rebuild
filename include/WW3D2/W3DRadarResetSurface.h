// W3DRadarResetSurface.h: the surface handle the back-buffer query returns.
// Its destructor shares SurfaceClass's body, and callers query it through SurfaceClass.
#pragma once
#ifndef BFME2_W3DRADARRESETSURFACE_H
#define BFME2_W3DRADARRESETSURFACE_H

#include "WW3D2/SurfaceClass.h"

class W3DRadarResetSurface : public SurfaceClass
{
public:
	W3DRadarResetSurface(IDirect3DSurface9 *surface) : SurfaceClass(surface) {}
	W3DRadarResetSurface(unsigned width, unsigned height, WW3DFormat format, _D3DPOOL pool)
		: SurfaceClass(width, height, format, pool) {}
	~W3DRadarResetSurface();
	void clear(bool white);
};

W3DRadarResetSurface getBackBufferSurface006e(int index);

typedef char W3DRadarResetSurfaceSize[(sizeof(W3DRadarResetSurface) == 4) ? 1 : -1];

#endif
