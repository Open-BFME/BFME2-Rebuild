// StrategicInGameUIBattleResolver.h: state handlers of the strategic battle resolver.
// PromptStateHandler reads the owning resolver state at +0x4; that state holds
// the participant at +0x14, whose player index lives at +0x30.
#pragma once
#ifndef BFME2_STRATEGICINGAMEUIBATTLERESOLVER_H
#define BFME2_STRATEGICINGAMEUIBATTLERESOLVER_H

namespace StrategicInGameUI {
namespace BattleResolver {
namespace Impl {

struct BattleParticipant
{
	char m_unknown[0x30];
	int m_playerIndex;
};

struct BattleResolverState
{
	char m_unknown[0x14];
	BattleParticipant *m_participant;
};

class PromptStateHandler
{
public:
	virtual void Update();
	void SendResolutionMethodMessage(int method);

private:
	BattleResolverState *m_state;
};

}
}
}

#endif
