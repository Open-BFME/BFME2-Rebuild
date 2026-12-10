#pragma once
#include "GameClient/UserInputTranslator.h"
#include "GameClient/ManualPhaseEnder.h"

namespace StrategicInGameUI
{
// A selection runs once per frame and can consume input before the phase does.
class SelectionBehavior
{
public:
	virtual ~SelectionBehavior() = 0;
	virtual void Update() = 0;
	virtual GameMessageDisposition Translate(const GameMessage *message) = 0;
};

class PlayerStatusDisplayer
{
public:
	GameMessageDisposition rva005CD690(const GameMessage *message);

private:
	char m_unknown[16];
};

namespace PlanningPhaseBehavior
{
class Impl : public UserInputTranslator
{
public:
	virtual GameMessageDisposition translateGameMessage(const GameMessage *message);
	virtual ~Impl();
	virtual int OnMouseLeftClick(const IRegion2D &region, int modifiers);

private:
	char m_unknown[36];
	SelectionBehavior *m_selection;
	SelectionBehavior *m_pendingSelection;
	ManualPhaseEnder m_phaseEnder;
	PlayerStatusDisplayer m_statusDisplayer;
};
}
}
