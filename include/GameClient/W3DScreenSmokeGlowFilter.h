// W3DScreenSmokeGlowFilter.h: the smoke glow screen filter (W3DDevice/GameClient/W3DShader/W3DScreenSmokeGlowFilter.cpp).
// It blurs the rendered scene through two render targets using a gaussian weight table.
// Only the first three slots of the virtual table are declared, so the class must not be constructed from this header.
#pragma once
#ifndef BFME2_W3DSCREENSMOKEGLOWFILTER_H
#define BFME2_W3DSCREENSMOKEGLOWFILTER_H

#include <vector>

struct IDirect3DTexture9;
struct IDirect3DSurface9;

class Rva007DCA80
{
public:
	virtual int init(void);
	virtual int shutdown(void);
	virtual bool preRender(bool &skipRender, int &scenePassMode);

protected:
	IDirect3DTexture9 *m_sceneTexture;
	IDirect3DTexture9 *m_glowTexture;
	int m_unusedInt;
	bool m_unusedFlag;
	float m_intensity;
	int m_radius;
	bool m_savedGlobalFlag;
	float m_colorRed;
	float m_colorGreen;
	float m_colorBlue;
	int m_frame;
	bool m_active;
	std::vector<float> m_weights;	// +0x34: really 12-byte samples, see GlowSampleVector in W3DScreenGlowFilter.h
	IDirect3DTexture9 *m_blurTextureA;
	IDirect3DTexture9 *m_blurTextureB;
	IDirect3DSurface9 *m_depthSurface;
	IDirect3DSurface9 *m_blurSurfaceA;
	IDirect3DSurface9 *m_blurSurfaceB;
};

#endif
