#pragma once

// Per-unit-type damage coefficients used by living world auto-resolve combat.
class AutoResolveArmor
{
public:
	float getCoefficient(int unitType);

	float m_header;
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
