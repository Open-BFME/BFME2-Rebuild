// LivingWorldScenario.h: scenario rules and start-region configuration for War of the Ring campaigns.
#pragma once
#ifndef BFME2_LIVINGWORLDSCENARIO_H
#define BFME2_LIVINGWORLDSCENARIO_H

#include <stddef.h>
#include "Common/AsciiString.h"
#include "Common/Vector.h"

class LivingWorldRegion;
struct PlayerPosition;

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
