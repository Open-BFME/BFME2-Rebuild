// RingEffect.h: global effect configuration parsed from INI.
#pragma once
#ifndef BFME2_RINGEFFECT_H
#define BFME2_RINGEFFECT_H

#include "Common/GameType.h"
#include "GameClient/EffectVector.h"

struct FieldParse;

struct RingEffect
{
	static const FieldParse m_fieldParseTable[];
	RingEffect *initDefaults();

	Real m_a;
	Real m_b;
	Real m_c[6];
	Real m_d[2];
	EffectVector m_vecB;
	EffectVector m_vecA;
	EffectVector m_vecC;
	Real m_e[2];
	Real m_f;
	Int m_g;
	Int m_h;
};

#endif
