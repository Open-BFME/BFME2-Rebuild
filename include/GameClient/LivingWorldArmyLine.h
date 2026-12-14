#pragma once

class Vector3;

class LivingWorldArmyLine
{
public:
	void allocatePoints(unsigned int count);

private:
	unsigned int m_count;
	Vector3 *m_points;
};
