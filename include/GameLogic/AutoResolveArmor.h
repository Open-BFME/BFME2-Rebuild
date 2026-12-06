#pragma once

#include "Common/AsciiString.h"

// Per-unit-type damage coefficients used by living world auto-resolve combat.
class AutoResolveArmor
{
public:
	AutoResolveArmor(const AsciiString &name, const AutoResolveArmor *base);
	float getCoefficient(int unitType);

	AsciiString m_name;
	float m_coefficient[8];
};

// Per-unit-type multipliers applied to a value in auto-resolve combat.
class AutoResolveModifier
{
public:
	float scale(float value, int unitType) const;

	float m_header;
	float m_factor[8];
};
