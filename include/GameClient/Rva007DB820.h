#pragma once
#include "WW3D2/dxwrapper.h"

// Common base of the fade screen filters; it owns the shared reset that drops
// every bound texture stage and the pixel shader.
class Rva007D6B70
{
protected:
	virtual void reset();
};

// The pre-render pass shared with the fade filter: it redirects rendering
// into the filter's own surface and clears it.
class Rva000F83A9FilterView : public Rva007D6B70
{
public:
	bool rva000F83A9(bool &skipRender, int &scenePassMode);

private:
	int m_unused04[6];
	IDirect3DSurface9 *m_renderSurface;
};

enum FilterModes;

class Rva007DB820 : public Rva007D6B70
{
public:
	int init();
	int shutdown();
	int set(FilterModes mode);

private:
	IDirect3DTexture9 *m_firstTexture;
	IDirect3DTexture9 *m_secondTexture;
	IDirect3DTexture9 *m_thirdTexture;
	int m_unused10;
	int m_unused14;
	IDirect3DSurface9 *m_secondSurface;
	IDirect3DSurface9 *m_firstSurface;
	int m_unused20[9];
	IDirect3DVertexBuffer9 *m_vertexBuffer;
	IDirect3DIndexBuffer9 *m_indexBuffer;
	IDirect3DTexture9 *m_fourthTexture;
	IDirect3DTexture9 *m_fifthTexture;
};
