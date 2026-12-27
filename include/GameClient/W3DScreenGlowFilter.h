// W3DScreenGlowFilter.h: the glow screen filters (W3DDevice/GameClient/W3DShader/W3DScreenGlowFilter.cpp).
// Member offsets come from the retail preRender bodies; member names describe how those bodies use them.
// ScreenHilightFilter's virtual table is incomplete and slot01 below is a stand-in, so these classes must not be
// constructed from this header.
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

// Set while RTS3DScene draws an object with only its emissive parts; the filters' postRender clears it.
extern bool bfmeOnlyEmissiveDraws;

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

// The virtual table has W3DFilterInterface's order. The class does not derive from it because shutdown is not virtual here.
class W3DScreenSmokeGlowFilter
{
public:
	virtual Int init(void);
	virtual Int slot01(void);		// the table entry of shutdown
	virtual Bool preRender(Bool &skipRender, CustomScenePassModes &scenePassMode);
	virtual Bool postRender(FilterModes mode, Coord2D &scrollDelta, Bool &doExtraRender, Coord2D *displaySize);
	virtual Bool setup(FilterModes mode);

	Int shutdown();

protected:
	virtual Int set(FilterModes mode);
public:
	virtual void reset();

	// The screen-space quad's vertex (FVF XYZRHW | TEX2), 0x20 bytes.
	struct TransLitTexVertex
	{
		struct Position
		{
			float x;
			float y;
			float z;
			float rhw;

			Position() {}
			Position(float px, float py, float pz, float prhw) : x(px), y(py), z(pz), rhw(prhw) {}
		} p;
		float u1;
		float v1;
		float u2;
		float v2;
	};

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
