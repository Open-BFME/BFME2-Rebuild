// LivingWorldVisual.h: a living-world map visual that owns a render object, its pickbox and shadow.
#pragma once
#ifndef BFME2_LIVING_WORLD_VISUAL_H
#define BFME2_LIVING_WORLD_VISUAL_H

#include "WWMath/Vector3.h"
#include "Common/Coord3D.h"

class RenderObjClass;
class Shadow;
class HAnimClass;
class AsciiString;
class Matrix3D;

class LivingWorldVisual
{
public:
	enum FadeState { FADE_NONE, FADE_IN, FADE_OUT, FADE_TIMED };

	virtual ~LivingWorldVisual();
	virtual void xferReserved1();
	virtual void xferReserved2();
	virtual void startFade();
	virtual void update();
	virtual void updateAnimation();
	virtual void updateShadow();
	virtual void setPositionInternal(const Coord3D &pos);
	virtual void setHouseColor(const int &color);
	virtual void reserved9();
	virtual void finishFade();
	virtual void cancelFade(bool visible);
	virtual void onFadeComplete(bool visible);
	virtual bool isEnabled();

	void removeShadow();
	void createShadow();
	RenderObjClass *createPickboxObject(const AsciiString *name);
	void setAnimationMode(int mode);
	void setOpacity(float opacity);
	void getPosition(Vector3 *pos);
	void hideSubObjects();
	void fadeIn(int duration, int delay);
	void fadeOut(int duration, int delay);
	void fadeTimed(int start, int fadeInEnd, int holdEnd, int fadeOutEnd, int delay, float target);
	void setPosition(const Coord3D *pos);
	bool isVisible();
	void rva003FBFF3(const Matrix3D &transform);
	void rva003FC291(float scale);
	void rva003FC7FC();	// destroys the particle system
	RenderObjClass *getRenderObject() const { return m_renderObj; }

protected:
	int m_unk04;
	RenderObjClass *m_renderObj;
	Shadow *m_shadow;
	int m_unk10;
	RenderObjClass *m_pickbox;
	HAnimClass *m_anim;
	int m_unk1C[4];
	FadeState m_fadeState;
	int m_fadeMode;
	int m_fadeDuration;
	int m_fadeFrame;
	int m_fadeStart;
	int m_fadeInEnd;
	int m_fadeHoldEnd;
	int m_fadeOutEnd;
	int m_moveMode;
	int m_fadeDelay;
	float m_fadeTarget;
	bool m_moving;
	Coord3D m_position;
	Vector3 m_destination;
	float m_moveRate;
	int m_unk78;
	float m_unk7C;
	int m_unk80[6];
	float m_opacity;
	int m_unk9C;
	Vector3 m_emissive;
};

#endif
