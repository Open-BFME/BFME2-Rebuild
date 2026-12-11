// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DShadowTexture: the texture-and-bounds record the projected shadows share per model (Zero Hour's W3DShadowTexture in
// W3DProjectedShadow.cpp). Target facts (retail game.dat): the constructor 0x00108BB4 stores the RefCountClass table VA 0x007CF9BC at +0 (count 1
// at +4) and the HashableClass table VA 0x007CF9B4 at +8 (NextHash +0xC); the hash table's key is the name buffer at +0x10 (Get_Key 0x005C4AD5 returns it);
// +0x30 is the owning TextureAsset handle (the destructor 0x00108CC4 releases it through 0x0061ED10), +0x34 the light position the shadow was last built for
// (setLightPosHistory 0x001085D7 copies three dwords), +0x40 a Matrix3x3 (three row constructors), +0x64 an AABoxClass (center, extent), +0x7C a SphereClass
// (getBoundingSphere 0x001085EF returns its address), +0x8C two Vector3 texture axes (setDecalUVAxis 0x00108603 copies both; the constructor seeds them).
// SIZE 0xA4.
#pragma once
#ifndef BFME2_W3DSHADOWTEXTURE_H
#define BFME2_W3DSHADOWTEXTURE_H

#include "WW3D2/TextureAsset.h"
#include "WWLib/RefCountClass.h"
#include "WWLib/HashableClass.h"
#include "WWMath/Vector3.h"
#include "WWMath/Matrix3x3.h"
#include "WWMath/AABoxClass.h"
#include "WWMath/SphereClass.h"

class HashTableClass;

class W3DShadowTexture : public RefCountClass, public HashableClass
{
public:
	W3DShadowTexture();
	virtual ~W3DShadowTexture();
	virtual const char *Get_Key() { return m_namebuf; }						// 0x005C4AD5 (folded)

	void Set_Name(const char *name);
	TextureAsset getTexture();
	void setLightPosHistory(Vector3 &pos);
	Vector3 &getLightPosHistory() { return m_lastLightPosition; }
	SphereClass &getBoundingSphere();
	void setDecalUVAxis(Vector3 &u, Vector3 &vec);

	char m_namebuf[32];														// +0x10 (two W3D_NAME_LEN)
	TextureAsset m_texture;														// +0x30
	Vector3 m_lastLightPosition;											// +0x34
	Matrix3x3 m_lastObjectOrientation;										// +0x40
	AABoxClass m_areaEffectBox;												// +0x64
	SphereClass m_areaEffectSphere;											// +0x7C
	Vector3 m_shadowUV[2];													// +0x8C
};
// Zero Hour's texture manager: the loaded shadow textures by name and the names that failed to load.
class W3DShadowTextureManager
{
public:
	W3DShadowTextureManager();
	~W3DShadowTextureManager();

	void invalidateCachedLightPositions();
	void freeAllTextures();

private:
	HashTableClass *m_texturePtrTable;
	HashTableClass *m_missingTextureTable;
};

typedef char W3DShadowTextureManagerSize[(sizeof(W3DShadowTextureManager) == 0x8) ? 1 : -1];
typedef char W3DShadowTextureSize[(sizeof(W3DShadowTexture) == 0xA4) ? 1 : -1];

#endif
