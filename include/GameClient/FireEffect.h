// FireEffect.h: global effect configuration parsed from INI.
#pragma once
#ifndef BFME2_FIREEFFECT_H
#define BFME2_FIREEFFECT_H

#include "Common/GameType.h"
#include "GameClient/EffectVector.h"

struct FieldParse;

struct FireEffect
{
	static const FieldParse m_fieldParseTable[];
	FireEffect *initDefaults();

	Real m_a;
	Real m_b;
	Real m_c[6];
	Real m_d[2];
	EffectVector m_vecB;
	EffectVector m_vecA;
	EffectVector m_vecC;
	Real m_e[2];
	Real m_f;
};

#endif
