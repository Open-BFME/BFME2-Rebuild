// LivingWorldScenario.h: scenario rules and start-region configuration for War of the Ring campaigns.
#pragma once
#ifndef BFME2_LIVINGWORLDSCENARIO_H
#define BFME2_LIVINGWORLDSCENARIO_H

#include <stddef.h>
#include "Common/AsciiString.h"
#include "Common/Vector.h"

class LivingWorldRegion;
struct PlayerPosition;

class ScenarioOwnedObjectView
{
public:
	virtual ~ScenarioOwnedObjectView();
};

class ScenarioOwnerView
{
public:
	void replaceScenario(ScenarioOwnedObjectView *scenario);

private:
	unsigned char m_unk00[0x1C];
	ScenarioOwnedObjectView *m_owned;
};

class LivingWorldScenario
{
public:
	class Scenario
	{
	public:
		Scenario();
		virtual ~Scenario();

		const PlayerPosition *getStartPositionInfo(const LivingWorldRegion &region);

		AsciiString m_label;
		AsciiString m_description;
		unsigned char m_unk0C[0x14];
		int m_maxPlayers;
	};
};
typedef char LivingWorldScenarioMaxPlayersOffset[offsetof(LivingWorldScenario::Scenario, m_maxPlayers) == 0x20 ? 1 : -1];

#endif
