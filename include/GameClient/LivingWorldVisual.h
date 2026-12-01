// LivingWorldVisual.h: a visual on the living-world campaign map.
// Layout: render object at +8, shadow render object at +0x14, idle animation
// at +0x18, fade state from +0x2C, map position at +0x5C.
#pragma once
#ifndef BFME2_LIVINGWORLDVISUAL_H
#define BFME2_LIVINGWORLDVISUAL_H

#include "WW3D2/RenderObjClass.h"
#include "Common/Coord3D.h"

class Xfer;

// The living-world campaign map's visual: a render object with its shadow,
// an idle animation and a timed fade.
class LivingWorldVisual
{
public:
	virtual ~LivingWorldVisual();
	virtual void crc(Xfer &xfer);
	virtual void xfer(Xfer &xfer);
	virtual void update();
	virtual void draw();
	virtual void render();
	virtual void preRender();
	virtual void setTransformPosition(const Coord3D &pos);
	virtual void setHouseColor(const int &color);

	void playIdleAnimation(int mode);
	void getPosition(Vector3 *pos);
	void markHighlighted();
	void fadeIn(int duration, int target);
	void fadeOut(int duration, int target);
	void setPosition(const Coord3D *pos);
	bool isVisible();

protected:
	int m_unk04;
	RenderObjClass *m_renderObj;
	int m_soundHandle;
	int m_unk10;
	RenderObjClass *m_shadowObj;
	HAnimClass *m_idleAnim;
	int m_unk1C[4];
	int m_fadeMode;
	int m_unk30;
	int m_fadeDuration;
	int m_fadeFrame;
	int m_fadeStart;
	int m_fadeEnd;
	int m_fadeA;
	int m_fadeB;
	int m_fadeKind;
	int m_fadeTarget;
	float m_fadeRate;
	int m_unk58;
	Coord3D m_position;
};

#endif
