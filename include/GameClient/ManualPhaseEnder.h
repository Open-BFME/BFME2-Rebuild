// ManualPhaseEnder.h: ends a strategic phase on the player's request, from the
// end-phase button or the space key. Collaborator names are invented from use.
#pragma once
#ifndef BFME2_MANUALPHASEENDER_H
#define BFME2_MANUALPHASEENDER_H

#include "Apt/AptRef.h"
#include "Common/GameMessageTranslator.h"
#include "Common/MessageStream.h"
#include "GameClient/PhaseListenerList.h"

class ManualPhaseEndHandler
{
public:
	virtual void EndPhase() = 0;
};

class ManualPhaseEndHud;

namespace StrategicInGameUI
{
class ManualPhaseEnder
{
public:
	void OnEndPhase();
	GameMessageDisposition Translate(const GameMessage *message);
	void Update();

	ManualPhaseEndHandler *m_handler;				// +0x00
	ManualPhaseEndHud *m_hud;						// +0x04
	Rva005CCBB0 *m_listeners;						// +0x08
	bool m_buttonBound;								// +0x0C
};
}

struct DelegateDesc
{
	StrategicInGameUI::ManualPhaseEnder *object;
	void (StrategicInGameUI::ManualPhaseEnder::*method)();
};

inline DelegateDesc MakeDelegate(StrategicInGameUI::ManualPhaseEnder *object,
	void (StrategicInGameUI::ManualPhaseEnder::*method)())
{
	DelegateDesc desc = { object, method };
	return desc;
}

// The counted handle to a bound button callback.
class Rva00579E47
{
public:
	Rva00579E47(const DelegateDesc &desc);

	AptRef<AptRefTarget> m_callback;				// +0x00
};

class EndPhaseButton
{
public:
	virtual void Slot0() = 0;
	virtual void SetEnabled(bool enabled) = 0;
	virtual void Slot2() = 0;
	virtual void Slot3() = 0;
	virtual void Slot4() = 0;
	virtual void SetClickHandler(const Rva00579E47 &handler) = 0;
};

class ManualPhaseEndHud
{
public:
	EndPhaseButton *GetEndPhaseButton() const;
};

#endif
