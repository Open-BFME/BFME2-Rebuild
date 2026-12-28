// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003FB602 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "GameClient/LivingWorldVisual.h"
#include "WW3D2/RenderObjClass.h"
#include "WWMath/Matrix3D.h"
#include "GameClient/ProjectedShadowManager.h"

bool Rva0010E87A_SetOpacity(RenderObjClass *robj, float opacity);
bool Rva0010E676_SetEmissive(RenderObjClass *robj, float r, float g, float b);

// FUNCTION: BFME2 0x003FB602 size=62 name=?setHouseColor@LivingWorldVisual@@UAEXABH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x003FB640 size=28 name=?rva003FB640@LivingWorldVisual@@QAEXXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::removeShadow()
{
	if (m_shadow) {
		TheW3DShadowManager->removeShadow(m_shadow);
		m_shadow = NULL;
	}
}

// FUNCTION: BFME2 0x003FB65C size=38 name=?rva003FB65C@Rva003FB65C@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::setAnimationMode(int mode)
{
	if (m_renderObj && m_anim)
		m_renderObj->Set_Animation(m_anim, 0.0f, mode);
}

// FUNCTION: BFME2 0x003FB682 size=67 name=?setOpacity@Rva003FB682@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::setOpacity(float opacity)
{
	if (opacity > 0.0f && opacity <= 1.0f) {
		Rva0010E87A_SetOpacity(m_renderObj, opacity);
		m_opacity = opacity;
	}
}

// FUNCTION: BFME2 0x003FB6C5 size=206 name=?rva003FB6C5@Rva003FD14DBase@@QAEXABVVector3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::setPositionInternal(const Coord3D &pos)
{
	if (m_renderObj) {
		Matrix3D transform = m_renderObj->Get_Transform();
		transform.Set_Translation(Vector3(pos.x, pos.y, pos.z));
		m_renderObj->Set_Transform(transform);
		if (m_pickbox)
			m_pickbox->Set_Transform(transform);
	}
}

// FUNCTION: BFME2 0x003FB793 size=52 name=?rva003FB793@Rva003F936EHost@@QAEXPAUVec3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::getPosition(Coord3D *pos)
{
	if (m_renderObj) {
		Vector3 position = m_renderObj->Get_Transform().Get_Translation();
		pos->set(position.X, position.Y, position.Z);
	}
}

// FUNCTION: BFME2 0x003FB7C7 size=20 name=?rva003FB7C7@Rva003FB7C7@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::hideSubObjects()
{
	if (m_renderObj)
		m_renderObj->_bfme_ro_flag110(1);
}

// FUNCTION: BFME2 0x003FB7DB size=493 name=?rva003FB7DB@Rva003FDCEB@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x003FB9C8 size=35 name=?rva003FB9C8@Rva003FB9C8@@QAEXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::fadeOut(int duration, int delay)
{
	m_fadeFrame = 0;
	m_fadeState = FADE_OUT;
	m_moveMode = FADE_OUT;
	m_fadeDelay = delay;
	m_fadeDuration = duration;
	startFade();
}

// FUNCTION: BFME2 0x003FB9EB size=35 name=?rva003FB9EB@Rva003FB9C8@@QAEXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::fadeIn(int duration, int delay)
{
	m_fadeFrame = 0;
	m_fadeState = FADE_IN;
	m_moveMode = FADE_IN;
	m_fadeDelay = delay;
	m_fadeDuration = duration;
	startFade();
}

// FUNCTION: BFME2 0x003FBA0E size=74 name=?rva003FBA0E@Rva003FBA0E@@QAEXHHHHHM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x003FBA58 size=140 name=?rva003FBA58@Rva003FBA58@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::finishFade()
{
	if (m_fadeDelay == 0) {
		if (m_renderObj) {
			if (m_fadeState == FADE_OUT || (m_fadeState == FADE_TIMED && m_fadeTarget == 0.0f))
				onFadeComplete(false);
		}
		m_fadeState = FADE_NONE;
	} else if (m_fadeDelay == 1) {
		if (m_fadeState == FADE_IN)
			fadeOut(m_fadeDuration, 1);
		else if (m_fadeState == FADE_OUT)
			fadeIn(m_fadeDuration, 1);
		else if (m_fadeState == FADE_TIMED)
			fadeTimed(m_fadeStart, m_fadeInEnd, m_fadeHoldEnd, m_fadeOutEnd, 1, m_fadeTarget);
	}
}

// FUNCTION: BFME2 0x003FBAE4 size=156 name=?rva003FBAE4@Rva003FBA58@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::cancelFade(bool visible)
{
	if (m_fadeState != FADE_NONE) {
		float opacity = visible ? 1.0f : 0.0f;
		if (m_fadeMode == 0)
			Rva0010E87A_SetOpacity(m_renderObj, opacity);
		else if (m_fadeMode == 1)
			Rva0010E676_SetEmissive(m_renderObj, m_emissive.X * opacity, m_emissive.Y * opacity, m_emissive.Z * opacity);
		onFadeComplete(visible);
		m_fadeState = FADE_NONE;
	}
}

// FUNCTION: BFME2 0x003FBB80 size=25 name=?setPosition@Rva003FBB80@@QAEXPBURva003FBB80Coord@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::setPosition(const Coord3D *pos)
{
	m_position = *pos;
	setPositionInternal(m_position);
}

// FUNCTION: BFME2 0x003FBB99 size=180 name=?rva003FBB99@Rva003FBA58@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x003FBC4D size=338 name=?rva003FBC4D@LivingWorldVisual@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x003FBD9F size=409 name=?rva003FBD9F@Rva003FD14DBase@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x003FBF38 size=24 name=?rva003FBF38@Rva003FBF38@@QAEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool LivingWorldVisual::isVisible()
{
	RenderObjClass *robj = m_renderObj;
	if (robj)
		return !robj->Is_Hidden();
	return false;
}
