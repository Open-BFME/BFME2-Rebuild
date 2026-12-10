// W3DSnowManager: the Direct3D snow (SnowManager's only concrete class; TheGameClient's createSnowManager 0x0004C5F8 allocates 0xB0 bytes for it). Target facts:
// the constructor 0x00093162 runs SnowManager's constructor 0x0020109B, stores the table VA 0x00BC8144 and zeroes +0x74..+0x8C, +0xA0, +0xA8, +0xAC and the
// floats +0x90, +0x94, +0x98, +0x9C, +0xA4. Slots: 0 the deleting destructor 0x00094626, 1 init 0x00094642, 9 reset 0x00093B3F, 10 update 0x000949D9,
// 14 updateIniSettings 0x00093ACB. SIZE 0xB0.
#pragma once
#ifndef BFME2_W3DSNOWMANAGER_H
#define BFME2_W3DSNOWMANAGER_H

#include "GameClient/SnowManager.h"
#include "WW3D2/TextureAsset.h"
#include "WWMath/Vector2.h"

class DX8IndexBufferClass;
struct IDirect3DVertexBuffer9;

class BfmeResetTextureRef : public TextureBaseClass
{
public:
	void clear();
};

class W3DSnowManager : public SnowManager
{
public:
	W3DSnowManager();
	virtual ~W3DSnowManager();												// slot 0, 0x00094626
	virtual void init();													// slot 1, 0x00094642
	virtual void reset();													// slot 9, 0x00093B3F
	virtual void update();													// slot 10, 0x000949D9
	virtual void updateIniSettings();										// slot 14, 0x00093ACB

	Bool ReAcquireResources();												// 0x0009390F

	void ReleaseResources();
	void rva00093457();
	Real rva000932E1();
	void rva00093349();
	void rva00093B5B();

private:
	void target_0009322D();
	void target_00094652();
	DX8IndexBufferClass *m_indexBuffer;
	TextureAsset m_snowTexture;
	IDirect3DVertexBuffer9 *m_vertexBuffer;
	Int m_dwBase;
	Int m_dwFlush;
	Int m_dwDiscard;
	Int m_leafDim;
	Real m_snowCeiling;
	Real m_heightTraveled;
	Vector2 m_unk0x98;
	Int m_totalRendered;
	Real m_cullOverscan;
	Int m_unk0xA8;															// +0xA8 cleared by reset
	Int m_unk0xAC;
};
typedef char W3DSnowManagerSize[(sizeof(W3DSnowManager) == 0xB0) ? 1 : -1];

#endif
