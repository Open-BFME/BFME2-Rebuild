// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003FB602 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/LivingWorldVisual.h"

// FUNCTION: BFME2 0x003FB602 size=62 name=?setHouseColor@LivingWorldVisual@@UAEXABH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FB640 size=28 name=?rva003FB640@LivingWorldVisual@@QAEXXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FB65C size=38 name=?rva003FB65C@Rva003FB65C@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::playIdleAnimation(int mode)
{
	if (m_renderObj && m_idleAnim)
		m_renderObj->Set_Animation(m_idleAnim, 0.0f, mode);
}

// FUNCTION: BFME2 0x003FB682 size=67 name=?setOpacity@Rva003FB682@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FB6C5 size=206 name=?rva003FB6C5@Rva003FD14DBase@@QAEXABVVector3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FB793 size=52 name=?rva003FB793@Rva003F936EHost@@QAEXPAUVec3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::getPosition(Vector3 *pos)
{
	RenderObjClass *renderObj = m_renderObj;
	if (renderObj)
		*pos = renderObj->Get_Transform().Get_Translation();
}

// FUNCTION: BFME2 0x003FB7C7 size=20 name=?rva003FB7C7@Rva003FB7C7@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::markHighlighted()
{
	if (m_renderObj)
		m_renderObj->_bfme_ro_flag110(1);
}

// FUNCTION: BFME2 0x003FB7DB size=493 name=?rva003FB7DB@Rva003FDCEB@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FB9C8 size=35 name=?rva003FB9C8@Rva003FB9C8@@QAEXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::fadeIn(int duration, int target)
{
	m_fadeFrame = 0;
	m_fadeMode = 2;
	m_fadeKind = 2;
	m_fadeTarget = target;
	m_fadeDuration = duration;
	update();
}

// FUNCTION: BFME2 0x003FB9EB size=35 name=?rva003FB9EB@Rva003FB9C8@@QAEXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::fadeOut(int duration, int target)
{
	m_fadeFrame = 0;
	m_fadeMode = 1;
	m_fadeKind = 1;
	m_fadeTarget = target;
	m_fadeDuration = duration;
	update();
}

// FUNCTION: BFME2 0x003FBA0E size=74 name=?rva003FBA0E@Rva003FBA0E@@QAEXHHHHHM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FBA58 size=140 name=?rva003FBA58@Rva003FBA58@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FBAE4 size=156 name=?rva003FBAE4@Rva003FBA58@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FBB80 size=25 name=?setPosition@Rva003FBB80@@QAEXPBURva003FBB80Coord@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldVisual::setPosition(const Coord3D *pos)
{
	m_position = *pos;
	setTransformPosition(m_position);
}

// FUNCTION: BFME2 0x003FBB99 size=180 name=?rva003FBB99@Rva003FBA58@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FBC4D size=338 name=?rva003FBC4D@LivingWorldVisual@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FBD9F size=409 name=?rva003FBD9F@Rva003FD14DBase@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FBF38 size=24 name=?rva003FBF38@Rva003FBF38@@QAEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool LivingWorldVisual::isVisible()
{
	RenderObjClass *renderObj = m_renderObj;
	if (renderObj)
		return !renderObj->Is_Hidden();
	return false;
}

