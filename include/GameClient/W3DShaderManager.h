// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DShaderManager.h: the manager for custom (non-W3D) shaders and the render-to-texture support the screen filters use
// (W3DDevice/GameClient/W3DShaderManager.cpp, retail 0x00075480..).
// Class shape and member names are Zero Hour's w3dshadermanager.h. Target facts (retail game.dat), where BFME 2 differs:
// - The class is all statics. The constructor 0x00075480 clears them: m_currentShader is set to -1 (0x00DE1F54), then
//   m_currentFilter (+0x5C), m_oldRenderSurface (+0x64), m_renderTexture (+0x68), m_newRenderSurface (+0x6C),
//   m_oldDepthSurface (+0x70), the byte m_renderingToTexture (+0x60), and the four render resource words at 0x00DE1F74..0x00DE1F80.
//   getRenderTexture 0x00075E36 returns m_renderTexture. The constructor clears two pass counts at 0x00DE1F1C, two shader
//   pointers at 0x00DE1F24, then ten independent filter pointers at 0x00DE1F2C.
// - The shader texture slots (setTexture 0x00072B25) hold texture handles (TextureAsset), eight of them from 0x00DE1F8C.
#pragma once
#ifndef BFME2_W3DSHADERMANAGER_H
#define BFME2_W3DSHADERMANAGER_H

#include "Common/GameType.h"
#include "Common/Coord2D.h"
#include "WW3D2/TextureAsset.h"
#include "WWLib/RefCountPtr.h"

struct IDirect3DTexture9;
struct IDirect3DSurface9;
struct IDirect3DPixelShader9;
struct IDirect3DVertexShader9;
struct IDirect3DVertexDeclaration9;
struct GlowSampleVector;
struct BfmeGaussianParams;
class Coord3D;
class Vector2;
class Vector3;
class TextureClass;

// Retail assigns a texture handle through one out-of-line copy of the reference-counted pointer's assignment.
template <> const RefCountPtr<TextureClass> &RefCountPtr<TextureClass>::operator=(const RefCountPtr<TextureClass> &rhs);

// A reference to a texture as the shader manager's slots hold it.
class TextureHandle : public RefCountPtr<TextureClass>
{
};

extern RefCountPtr<TextureClass> g_shaderTextureSlots[8];
// Zero Hour's filter list (view.h): the four entries match the four-dword filter table the constructor clears.
enum FilterTypes
{
	FT_NULL_FILTER = 0,
	FT_VIEW_BW_FILTER,
	FT_VIEW_MOTION_BLUR_FILTER,
	FT_VIEW_CROSSFADE,
	FT_VIEW_DEFAULT,
	FT_MAX
};

// Zero Hour's GameLOD.h CPU and video chipset classifications.
enum CpuType
{
	XX,
	P3,
	P4,
	K7
};

enum ChipsetType
{
	DC_UNKNOWN,
	DC_VOODOO2,
	DC_VOODOO3,
	DC_VOODOO4,
	DC_VOODOO5,
	DC_TNT,
	DC_TNT2,
	DC_GEFORCE2,
	DC_RADEON,
	DC_GENERIC_PIXEL_SHADER_1_1,
	DC_GEFORCE3,
	DC_GEFORCE4,
	DC_GENERIC_PIXEL_SHADER_1_4,
	DC_RADEON_8500,
	DC_GENERIC_PIXEL_SHADER_2_0,
	DC_RADEON_9700,
	DC_MAX
};

// Custom shader dispatch table. ShroudTextureShader installs these four slots in 0x000F5B56.
class W3DShaderInterface
{
public:
	virtual int set(int pass);
	virtual void reset(void);
	virtual int init(void) = 0;
	virtual int shutdown(void);
};

// The out-of-line texture binder the screen filters call; DXWrapper::Set_Texture is its inline sibling.
void BFME2Set_Texture(unsigned stage, const TextureAsset &texture);

class W3DShaderManager
{
public:
	// 0x000754BC..0x000754CB clears two pass counts and two shader pointers.
	// ShroudTextureShader::init 0x000F5B43 registers at slot 1.
	enum ShaderTypes
	{
		ST_INVALID,
		ST_SHROUD_TEXTURE,
		ST_MAX
	};

	W3DShaderManager(void);
	static void init(void);
	static void createDependentResources(void);
	static void releaseDependentResources(void);
	static void createGaussianVector(void *samples, BfmeGaussianParams *params);
	static void shutdown(void);
	static ChipsetType getChipset(void);
	static void determineChipset(void);
	static int getShaderPasses(ShaderTypes shader);
	static int setShader(ShaderTypes shader, int pass);
	// Zero Hour's names. The map spells both as free functions by address; they call slots 2 and 3 of the filter.
	static bool filterPreRender(int filter, bool &skipRender, int &scenePassMode);
	static bool filterPostRender(int filter, int mode, Coord2D &scrollDelta, bool &doExtraRender, Coord2D &displaySize);
	static bool filterSetup(int filter, int mode);
	static void drawViewport(Int color, Bool useTexture, const Vector2 *uvScale);
	static void drawQuad(int width, int height);
	static void resetShader(ShaderTypes shader);		// 0x00075695
	static void setTexture(int stage, const TextureHandle &texture);	// 0x00072B25
	static void startRenderToTexture(void);
	static IDirect3DTexture9 *endRenderToTexture(void);
	static IDirect3DTexture9 *getRenderTexture(void);
	static bool isRenderingToTexture(void) { return m_renderingToTexture; }		// out-of-line copy 0x000A60EA
	static bool canRenderToTexture(void) { return m_oldRenderSurface && m_newRenderSurface; }	// out-of-line copy 0x000F630C
	static bool testMinimumRequirements(ChipsetType *videoChipType, CpuType *cpuType, int *cpuFreq, unsigned __int64 *numRAM, float *intBenchIndex, float *floatBenchIndex, float *memBenchIndex);
	static void performGlow(float weightScale, const GlowSampleVector *samples, int textureSize, IDirect3DTexture9 *sourceTexture, IDirect3DSurface9 *tempSurface, IDirect3DTexture9 *tempTexture, IDirect3DSurface9 *destSurface);
	static long loadAndCreateVertexShader(const char *strFilePath, IDirect3DVertexShader9 **pHandle);
	static long loadAndCreatePixelShader(const char *strFilePath, IDirect3DPixelShader9 **pHandle);
	static long loadAndAssemblePixelShader(const char *strFilePath, IDirect3DPixelShader9 **pHandle);

protected:
	static ShaderTypes m_currentShader;					// 0x00DE1F54
	static FilterTypes m_currentFilter;					// 0x00DE1F5C
	static bool m_renderingToTexture;					// 0x00DE1F60
	static IDirect3DSurface9 *m_oldRenderSurface;		// 0x00DE1F64
	static IDirect3DTexture9 *m_renderTexture;			// 0x00DE1F68
	static IDirect3DSurface9 *m_newRenderSurface;		// 0x00DE1F6C
	static IDirect3DSurface9 *m_oldDepthSurface;		// 0x00DE1F70
	static IDirect3DPixelShader9 *m_dwGlowPixelShader;
	static IDirect3DVertexShader9 *m_dwGlowVertexShader;
	static ChipsetType m_currentChipset;
};

// Zero Hour's wrapper for GameLODManager (0x000768F5): calls the member of the same name.
bool testMinimumRequirements(ChipsetType *videoChipType, CpuType *cpuType, int *cpuFreq, unsigned __int64 *numRAM, float *intBenchIndex, float *floatBenchIndex, float *memBenchIndex);

// Screen filters (Zero Hour w3dshadermanager.h). BFME 2 adds a trailing Coord2D pointer to postRender.
enum CustomScenePassModes
{
	SCENE_PASS_DEFAULT,
	SCENE_PASS_ALPHA_MASK
};

// Zero Hour's CommandXlat.h list; BFME 2 inserts one entry ahead of the motion blur modes and one before the pan mode.
enum FilterModes
{
	FM_NULL_MODE = 0,
	FM_VIEW_BW_BLACK_AND_WHITE,
	FM_VIEW_BW_RED_AND_WHITE,
	FM_VIEW_BW_GREEN_AND_WHITE,
	FM_VIEW_CROSSFADE_CIRCLE = 4,
	FM_VIEW_MB_IN_AND_OUT_ALPHA = 7,
	FM_VIEW_MB_IN_AND_OUT_SATURATE,
	FM_VIEW_MB_IN_ALPHA,
	FM_VIEW_MB_OUT_ALPHA,
	FM_VIEW_MB_IN_SATURATE,
	FM_VIEW_MB_OUT_SATURATE,
	FM_VIEW_MB_END_PAN_ALPHA,
	FM_VIEW_MB_PAN_ALPHA = 16
};

class W3DFilterInterface
{
public:
	virtual Int init(void) = 0;
	virtual Int shutdown(void) { return TRUE; }
	virtual Bool preRender(Bool &skipRender, CustomScenePassModes &scenePassMode) { skipRender = false; return false; }
	virtual Bool postRender(FilterModes mode, Coord2D &scrollDelta, Bool &doExtraRender, Coord2D *zoomDelta) { return false; }
	virtual Bool setup(FilterModes mode) { return false; }
protected:
	virtual Int set(FilterModes mode) = 0;
	virtual void reset(void) = 0;
};

// Zero Hour's W3DFilters: the filter table W3DShaderManager owns (one entry per FilterTypes).
extern W3DFilterInterface *W3DFilters[];

class ScreenBWFilter : public W3DFilterInterface
{
public:
	virtual Int init(void);
	virtual Int shutdown(void);
	virtual Bool preRender(Bool &skipRender, CustomScenePassModes &scenePassMode);
	static void setFadeParameters(Int fadeFrames, Int direction)
	{
		m_curFadeFrame = 0;
		m_fadeFrames = fadeFrames;
		m_fadeDirection = direction;
	}

	static Int m_fadeDirection;
	static Int m_fadeFrames;
	static Int m_curFadeFrame;
	static Real m_curFadeValue;

protected:
	virtual Int set(FilterModes mode);
	virtual void reset(void);
	IDirect3DPixelShader9 *m_pixelShader;
};

extern ScreenBWFilter screenBWFilter;

class ScreenMotionBlurFilter : public W3DFilterInterface
{
	friend class W3DView;

public:
	virtual Int init(void);
	virtual Bool preRender(Bool &skipRender, CustomScenePassModes &scenePassMode);
	virtual Bool postRender(FilterModes mode, Coord2D &scrollDelta, Bool &doExtraRender, Coord2D *displaySize);
	virtual Bool setup(FilterModes mode);
	virtual Int set(FilterModes mode);
	virtual void reset(void);

	static void setZoomToPos(const Coord3D *pos);

protected:
	struct TransLitTexVertex
	{
		TransLitTexVertex();
		struct Position
		{
			float x, y, z, rhw;
			Position() {}
			Position(float px, float py, float pz, float prhw) : x(px), y(py), z(pz), rhw(prhw) {}
		} p;
		unsigned long color;
		float u, v;
	};

	enum
	{
		MAX_COUNT = 60,
		DEFAULT_PAN_FACTOR = 30
	};
	Int m_maxCount;
	Int m_lastFrame;
	Bool m_decrement;
	Bool m_skipRender;
	Bool m_additive;
	Bool m_doZoomTo;
	Coord2D m_priorDelta;
	Int m_panFactor;
	static Coord3D m_zoomToPos;
	static Bool m_zoomToValid;
};

inline ScreenMotionBlurFilter::TransLitTexVertex::TransLitTexVertex() {}

// Fades from the previous view to the current one through a mask texture. All state is static.
class ScreenCrossFadeFilter : public W3DFilterInterface
{
public:
	virtual Int init(void);
	virtual Int shutdown(void);
	virtual Bool preRender(Bool &skipRender, CustomScenePassModes &scenePassMode);
	virtual Bool postRender(FilterModes mode, Coord2D &scrollDelta, Bool &doExtraRender, Coord2D *zoomDelta);
	virtual void reset(void);
	static void setFadeParameters(Int fadeFrames, Int direction)
	{
		m_curFadeFrame = 0;
		m_fadeFrames = fadeFrames;
		m_fadeDirection = direction;
	}

	static Int m_fadeDirection;
	static Int m_fadeFrames;
	static Int m_curFadeFrame;

protected:
	// The screen-space quad's vertex (FVF XYZRHW | DIFFUSE | TEX2), 0x24 bytes.
	struct TransLitTexVertex
	{
		// Screen-space position (x, y, z, rhw), laid out like a four-float vector.
		struct Position
		{
			float x;
			float y;
			float z;
			float rhw;

			Position() {}
			Position(float px, float py, float pz, float prhw) : x(px), y(py), z(pz), rhw(prhw) {}
		} p;
		unsigned long color;
		float u;
		float v;
		float u1;
		float v1;
	};

	virtual Int set(FilterModes mode);
	Bool updateFadeLevel(void);

	static float m_curFadeValue;
	static bool m_skipRender;
	static TextureBaseClass m_fadePatternTexture;
};

extern ScreenCrossFadeFilter screenCrossFadeFilter;

#endif
