#pragma once

// One entry of an ArmyDefinition: the share of the army per difficulty tier.
class ArmyMemberDefinition
{
public:
	float *getPercentageOfArmy(int level);

private:
	int m_unused;
	float m_percentageOfArmy[3];
};
