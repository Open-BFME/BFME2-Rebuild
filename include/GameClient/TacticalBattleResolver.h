#pragma once

#include "GameClient/StrategicVeterancy.h"

namespace StrategicInGameUI {
namespace TacticalBattleResolver {

class BattleState
{
public:
	virtual ~BattleState();
	virtual void Update();
};

// Owns the resolver state and clears it before invoking its destructor.
template <class State>
class BattleStateOwner
{
public:
	~BattleStateOwner();

private:
	State *m_state;
};

template <class State>
BattleStateOwner<State>::~BattleStateOwner()
{
	State *state = m_state;
	m_state = 0;
	::delete state;
}

class Impl
{
public:
	~Impl();

private:
	char m_unknown[4];
	StrategicVeterancy::Data *m_data;
	BattleStateOwner<BattleState> m_state;
};

}
}
