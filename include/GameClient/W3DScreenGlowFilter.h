// W3DScreenGlowFilter.h: the glow screen filters (W3DDevice/GameClient/W3DShader/W3DScreenGlowFilter.cpp).
// Member offsets come from the retail preRender bodies; member names describe how those bodies use them.
// Only preRender is declared of the virtual table so far, so these classes must not be constructed from this header.
#pragma once
#ifndef BFME2_W3DSCREENGLOWFILTER_H
#define BFME2_W3DSCREENGLOWFILTER_H

#include <vector>
#include "Common/GameType.h"
#include "GameClient/W3DShaderManager.h"

struct IDirect3DPixelShader9;
struct IDirect3DVertexShader9;
struct IDirect3DTexture9;
struct IDirect3DSurface9;

// One blur tap.
struct GlowSample
{
	Real m_x;
	Real m_y;
	Real m_z;
};

// The blur taps W3DShaderManager::createGaussianVector fills.
struct GlowSampleVector
{
	std::vector<GlowSample> m_samples;
};

// The two-Gaussian blur description built from the INI glow settings.
struct BfmeGaussianParams
{
	Int m_gaussianCount;
	Int m_diameter;
	Real m_radiusScale1;
	Real m_amplitude1;
	Real m_radiusScale2;
	Real m_amplitude2;
};

// Set when the glow settings change, so the filters rebuild their blur taps before the next render.
void clearDirty();
Bool isDirty();

class ScreenHilightFilter
{
public:
	enum { BLUR_TARGET_COUNT = 1 };

	virtual Bool preRender(Bool &skipRender, CustomScenePassModes &scenePassMode);

	Int shutdown();

protected:
	virtual Int set(FilterModes mode);

public:
	IDirect3DPixelShader9 *m_pixelShader;
	IDirect3DVertexShader9 *m_vertexShader;
	Int m_textureSize;
	Int m_blurIndex;
	Bool m_isRendering;
	GlowSampleVector m_blurSamples;
	IDirect3DTexture9 *m_sceneTexture;
	IDirect3DTexture9 *m_blurTexture[BLUR_TARGET_COUNT];
	IDirect3DSurface9 *m_sceneSurface;
	IDirect3DSurface9 *m_blurSurface[BLUR_TARGET_COUNT];
};

class W3DScreenSmokeGlowFilter
{
public:
	virtual Bool preRender(Bool &skipRender, CustomScenePassModes &scenePassMode);
	virtual void reset();

	Int shutdown();

	IDirect3DPixelShader9 *m_pixelShader;
	Int m_textureSize;
	Bool m_isRendering;
	GlowSampleVector m_blurSamples;
	IDirect3DTexture9 *m_workTexture;
	IDirect3DTexture9 *m_sceneTexture;
	IDirect3DSurface9 *m_workSurface;
	IDirect3DSurface9 *m_sceneSurface;
};

#endif
