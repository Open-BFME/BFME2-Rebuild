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

#include "WW3D2/TextureAsset.h"
#include "WWLib/RefCountPtr.h"

struct IDirect3DTexture9;
struct IDirect3DSurface9;
struct IDirect3DPixelShader9;
struct IDirect3DVertexShader9;
struct IDirect3DVertexDeclaration9;
class Coord2D;
class Vector2;
class Vector3;

struct GlowSampleVector
{
	Vector3 *m_start;
	Vector3 *m_finish;
	Vector3 *m_endOfStorage;
};

struct BfmeGaussianParams
{
	int components;
	int taps;
	float coefficient0;
	float amplitude0;
	float coefficient1;
	float amplitude1;
};

enum FilterModes;
enum CustomScenePassModes;

// Zero Hour's filter list (view.h): BFME 2 expands the filter table to ten slots.
enum FilterTypes
{
	FT_NULL_FILTER = 0,
	FT_VIEW_BW_FILTER,
	FT_VIEW_MOTION_BLUR_FILTER,
	FT_VIEW_CROSSFADE,
	FT_VIEW_DEFAULT,
	FT_MAX = 10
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

// Screen filter dispatch table (Zero Hour's W3DFilterInterface; BFME 2 passes a fourth Coord2D * to postRender).
class W3DFilterInterface
{
public:
	virtual int init(void) = 0;
	virtual int shutdown(void);
	virtual bool preRender(bool &skipRender, CustomScenePassModes &scenePassMode);
	virtual bool postRender(FilterModes mode, Coord2D &scrollDelta, bool &doExtraRender, Coord2D *texCoordOffset);
	virtual bool setup(FilterModes mode);
protected:
	virtual int set(FilterModes mode) = 0;
	virtual void reset(void) = 0;
};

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
	static void shutdown(void);
	static ChipsetType getChipset(void);
	static void determineChipset(void);
	static int getShaderPasses(ShaderTypes shader);
	static int setShader(ShaderTypes shader, int pass);
	static void resetShader(ShaderTypes shader);		// 0x00075695
	static bool filterPreRender(FilterTypes filter, bool &skipRender, CustomScenePassModes &scenePassMode);
	static bool filterPostRender(FilterTypes filter, FilterModes mode, Coord2D &scrollDelta, bool &doExtraRender, Coord2D *texCoordOffset);
	static bool filterSetup(FilterTypes filter, FilterModes mode);
	static void drawViewport(int color, bool useCustomUV, const Vector2 *uvScale);
	static void drawQuad(int width, int height);
	static void startRenderToTexture(void);
	static IDirect3DTexture9 *endRenderToTexture(void);
	static IDirect3DTexture9 *getRenderTexture(void);
	static bool isRenderingToTexture(void) { return m_renderingToTexture; }		// out-of-line copy 0x000A60EA
	static bool canRenderToTexture(void) { return m_oldRenderSurface && m_newRenderSurface; }	// out-of-line copy 0x000F630C
	static bool testMinimumRequirements(ChipsetType *videoChipType, CpuType *cpuType, int *cpuFreq, unsigned __int64 *numRAM, float *intBenchIndex, float *floatBenchIndex, float *memBenchIndex);
	static int setShroudTex(int stage);
	static void performGlow(float weightScale, const GlowSampleVector *samples, int textureSize, IDirect3DTexture9 *sourceTexture, IDirect3DSurface9 *tempSurface, IDirect3DTexture9 *tempTexture, IDirect3DSurface9 *destSurface);
	static long loadAndCreateVertexShader(const char *strFilePath, IDirect3DVertexShader9 **pHandle);
	static long loadAndCreatePixelShader(const char *strFilePath, IDirect3DPixelShader9 **pHandle);
	static long loadAndAssemblePixelShader(const char *strFilePath, IDirect3DPixelShader9 **pHandle);
	static void createGaussianVector(void *kernel, BfmeGaussianParams *params);

	static IDirect3DSurface9 *m_oldRenderSurface;		// 0x00DE1F64
	static IDirect3DTexture9 *m_renderTexture;			// 0x00DE1F68

protected:
	static int m_currentShaderPass;
	static ShaderTypes m_currentShader;					// 0x00DE1F54
	static ChipsetType m_currentChipset;
	static FilterTypes m_currentFilter;					// 0x00DE1F5C
	static bool m_renderingToTexture;					// 0x00DE1F60
	static IDirect3DSurface9 *m_newRenderSurface;		// 0x00DE1F6C
	static IDirect3DSurface9 *m_oldDepthSurface;		// 0x00DE1F70
	static IDirect3DPixelShader9 *m_dwGlowPixelShader;
	static IDirect3DVertexShader9 *m_dwGlowVertexShader;
	static RefCountPtr<TextureClass> m_Textures[8];
};

bool testMinimumRequirements(ChipsetType *videoChipType, CpuType *cpuType, int *cpuFreq, unsigned __int64 *numRAM, float *intBenchIndex, float *floatBenchIndex, float *memBenchIndex);

#endif
