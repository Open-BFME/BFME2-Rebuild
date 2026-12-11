// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DProjectedShadow.h: projected shadow and dual decal shadow instances.
#pragma once
#ifndef BFME2_W3DPROJECTEDSHADOW_H
#define BFME2_W3DPROJECTEDSHADOW_H

#include <stddef.h>
#include "WW3D2/Shadow.h"
#include "WWMath/Vector3.h"

class RenderObjClass;
class W3DShadowTexture;

class W3DProjectedShadow : public Shadow
{
public:
	W3DProjectedShadow();
	virtual ~W3DProjectedShadow();
	virtual void release();

	void init();
	void reset();
	void update();
	void updateTexture(Vector3 &lightPos);
	void releaseReferences();
	void setRenderObject(RenderObjClass *robj);
	void setTexture(Int index, W3DShadowTexture *texture);
	void setIsDirectional(Bool directional);
	void setAllowUpdates(Bool allow);
	Bool getIsDirectional() const;
	Bool getAllowUpdates() const;

	W3DShadowTexture *m_shadowTexture[2];
	RenderObjClass *m_robj;
	Bool m_allowWorldAlign;
	Real m_offsetX;
	Real m_offsetY;
	Int m_unk0x80;
	Bool m_isDirectional;
	Bool m_allowUpdates;
	Vector3 m_lastLightPosition;
	UnsignedInt m_unk0x94[16];
	UnsignedInt m_unk0xD4[16];
	W3DProjectedShadow *m_next;
};

class W3DDualDecalShadow : public Shadow
{
public:
	W3DDualDecalShadow();
	virtual ~W3DDualDecalShadow();

	void reset();
	void releaseTexture();

	W3DShadowTexture *m_shadowTexture;
	Real m_decalOffsetX;
	Real m_decalOffsetY;
};

class W3DDualProjectedShadow : public ShadowBase
{
public:
	W3DDualProjectedShadow();
	virtual ~W3DDualProjectedShadow();
	virtual void release();

	void releaseTextures();
	void setTexture(Int index, W3DShadowTexture *texture);
	W3DShadowTexture *getTexture(Int index);
	void setDecalOffset(Int index, Real offsetX, Real offsetY);
	void getSize(Int index, Real *sizeX, Real *sizeY) const { W3DDualDecalShadow *shadow = m_shadows[index]; *sizeX = shadow->m_width; *sizeY = shadow->m_height; }
	Real getAngle(Int index) const { return m_shadows[index]->m_angle; }
	Real getAngle() const { return m_angle; }
	void getPosition(Int index, Coord3D *pos) const { W3DDualDecalShadow *shadow = m_shadows[index]; *pos = shadow->m_position; }
	void getDecalOffset(Int index, Real *offsetX, Real *offsetY) const;

	W3DDualDecalShadow *m_shadows[2];
	RenderObjClass *m_robj;
	W3DDualProjectedShadow *m_next;
};

// The smallest and largest of a decal's four projected corners along one axis.
struct DecalRange
{
	DecalRange() : lo(0.0f), hi(0.0f) {}
	DecalRange(Real low, Real high) { lo = low; hi = high; }

	Real lo;
	Real hi;
};

typedef char W3DProjectedShadowSize[(sizeof(W3DProjectedShadow) == 0x118) ? 1 : -1];
typedef char W3DProjectedShadowNextOffset[(offsetof(W3DProjectedShadow, m_next) == 0x114) ? 1 : -1];
typedef char W3DDualDecalShadowSize[(sizeof(W3DDualDecalShadow) == 0x74) ? 1 : -1];
typedef char W3DDualDecalShadowOffsetX[(offsetof(W3DDualDecalShadow, m_decalOffsetX) == 0x6C) ? 1 : -1];
typedef char W3DDualProjectedShadowSize[(sizeof(W3DDualProjectedShadow) == 0x68) ? 1 : -1];
typedef char W3DDualProjectedShadowPairOffset[(offsetof(W3DDualProjectedShadow, m_shadows) == 0x58) ? 1 : -1];

#endif
