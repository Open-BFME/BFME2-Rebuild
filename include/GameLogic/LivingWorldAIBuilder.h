// LivingWorldAIBuilder.h: the living-world AI's build scorer and the information it queries. Only the fields read so far are recovered.
#pragma once
#ifndef BFME2_LIVINGWORLDAIBUILDER_H
#define BFME2_LIVINGWORLDAIBUILDER_H

// The per-region record the AI builder scores; only the fields read here are recovered.
struct BuilderRegionInfo
{
	unsigned char m_unk0x00[0x14];
	int m_regionKey;					// passed by address to the information queries
};

class BuilderHero;

// The AI's information service, queried for the heroes it knows of in a region.
class LivingWorldAIInformation
{
public:
	BuilderHero *findHero(int player, int *regionKey, int *count);
};

class LivingWorldAIBuilder
{
public:
	float scoreHeroes(int player, LivingWorldAIInformation *info, BuilderRegionInfo *const &region);
	float scoreUnits(int player, int level, LivingWorldAIInformation *info, BuilderRegionInfo *const &region);
	float scoreDefense(int player, int level, LivingWorldAIInformation *info, BuilderRegionInfo *const &region);
	float scoreNextUnits(int player, int level, LivingWorldAIInformation *info, BuilderRegionInfo *const &region);
	float scoreNextDefense(int player, int level, LivingWorldAIInformation *info, BuilderRegionInfo *const &region);

private:
	int m_unitWeight;
	int m_defenseWeight;
	int m_templateWeight;
	int m_heroWeight;
};

#endif
