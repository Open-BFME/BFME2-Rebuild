// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00309DF6 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "GameClient/GlowEffect.h"
#include "GameClient/RingEffect.h"
#include "GameClient/FireEffect.h"

extern GlowEffect TheGlowEffect;
extern GlowEffect TheGlowEffectDefaults;
extern RingEffect TheRingEffect;
extern RingEffect TheRingEffectDefaults;
extern FireEffect TheFireEffect;
extern FireEffect TheFireEffectDefaults;
extern Bool TheGlowEffectDirty;

// FUNCTION: BFME2 0x00309DF6 size=40 name=?initialize@Rva00309DF6Fields@@QAEPAV1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
GlowEffect *GlowEffect::initDefaults()
{
	m_glowEnabled = false;
	m_glowDiameter = 17;
	m_glowIntensity = 1.0f;
	m_glowTextureWidth = 256;
	m_terrainGlow = false;
	m_multipassGlowEnabled = false;
	return this;
}
// FUNCTION: BFME2 0x00309E1E size=6 name=?Rva00309E1EGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00309E24 size=6 name=?Rva00309E24Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00309E2A size=6 name=?getFireEffectFieldParseTable@@YAHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
const FieldParse *getFireEffectFieldParseTable()
{
	return FireEffect::m_fieldParseTable;
}
// FUNCTION: BFME2 0x00309E30 size=27 name=?bfmeReset@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void bfmeReset()
{
	TheGlowEffect = TheGlowEffectDefaults;
	TheGlowEffectDirty = true;
}
// FUNCTION: BFME2 0x00309E4B size=6 name=?GetGlowEffect@@YAPAUGlowEffect@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
GlowEffect *GetGlowEffect()
{
	return &TheGlowEffect;
}
// FUNCTION: BFME2 0x00309E51 size=20 name=?bfmeCopyTable@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void bfmeCopyTable()
{
	TheRingEffect = TheRingEffectDefaults;
}
// FUNCTION: BFME2 0x00309E65 size=6 name=?Rva00309E65Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00309E6B size=20 name=?bfmeCopySecond@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void bfmeCopySecond()
{
	TheFireEffect = TheFireEffectDefaults;
}
// FUNCTION: BFME2 0x00309E7F size=6 name=?Rva00309E7FGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00309E85 size=158 name=?rva00309E85@RingEffect@@QAEPAU1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
RingEffect *RingEffect::initDefaults()
{
	m_a = 4.0f;
	m_b = 0.7f;
	m_c[0] = 1.0f;
	m_c[1] = 1.0f;
	m_c[2] = 1.0f;
	m_c[3] = 1.0f;
	m_c[4] = 1.0f;
	m_c[5] = 1.0f;
	m_d[1] = 1.0f;
	m_d[0] = 1.0f;
	m_vecA.x = 0.5f;
	m_vecA.y = 0.5f;
	m_vecA.z = 0.5f;
	m_vecC = m_vecA;
	m_vecB = m_vecA;
	m_e[0] = 1.0f;
	m_e[1] = 1.0f;
	m_f = 5.0f;
	m_g = 3;
	m_h = 1;
	return this;
}
// FUNCTION: BFME2 0x00309F23 size=144 name=?initDefaults@FireEffect@@QAEPAU1@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FireEffect *FireEffect::initDefaults()
{
	m_a = 4.0f;
	m_b = 0.7f;
	m_c[0] = 1.0f;
	m_c[1] = 1.0f;
	m_c[2] = 1.0f;
	m_c[3] = 1.0f;
	m_c[4] = 1.0f;
	m_c[5] = 1.0f;
	m_d[1] = 1.0f;
	m_d[0] = 1.0f;
	m_vecA.x = 0.5f;
	m_vecA.y = 0.5f;
	m_vecA.z = 0.5f;
	m_vecC = m_vecA;
	m_vecB = m_vecA;
	m_e[0] = 1.0f;
	m_e[1] = 1.0f;
	m_f = 5.0f;
	return this;
}
// FUNCTION: BFME2 0x00309FB3 size=74 name=?parseGlowEffect@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseGlowEffect(INI *ini)
{
	TheGlowEffect = TheGlowEffectDefaults;
	ini->initFromINI(&TheGlowEffect, GlowEffect::m_fieldParseTable);
	if (ini->getLoadType() != INI_LOAD_CREATE_OVERRIDES && ini->getLoadType() != 4)
		TheGlowEffectDefaults = TheGlowEffect;
	TheGlowEffectDirty = true;
}
// FUNCTION: BFME2 0x00309FFD size=67 name=?parseRingEffect@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseRingEffect(INI *ini)
{
	TheRingEffect = TheRingEffectDefaults;
	ini->initFromINI(&TheRingEffect, RingEffect::m_fieldParseTable);
	if (ini->getLoadType() != INI_LOAD_CREATE_OVERRIDES && ini->getLoadType() != 4)
		TheRingEffectDefaults = TheRingEffect;
}
// FUNCTION: BFME2 0x0030A040 size=67 name=?parseFireEffect@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseFireEffect(INI *ini)
{
	TheFireEffect = TheFireEffectDefaults;
	ini->initFromINI(&TheFireEffect, FireEffect::m_fieldParseTable);
	if (ini->getLoadType() != INI_LOAD_CREATE_OVERRIDES && ini->getLoadType() != 4)
		TheFireEffectDefaults = TheFireEffect;
}
