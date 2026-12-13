#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
// Reference-counted handler the HUD installs for the button's click; the
// clicked callback invokes its second virtual slot.
class EndTurnButtonClickedHandler : public AptRefTarget
{
public:
	virtual void Invoke() = 0;
};

typedef AptRef<EndTurnButtonClickedHandler> EndTurnButtonClickedHandlerRef;

// The interface the HUD holds. Its own table is seven pure-call slots, which
// the implementation's destructor restores on the way out.
class EndTurnButton
{
public:
	virtual bool IsEnabled() const = 0;
	virtual void DoSetEnabled(bool enabled) = 0;
	virtual void DoPlayAlertFlash() = 0;
	virtual void DoHaltAlertFlash() = 0;
	virtual const EndTurnButtonClickedHandlerRef &GetClickedHandler() const = 0;
	virtual void SetClickedHandler(const EndTurnButtonClickedHandlerRef &handler) = 0;
	virtual void ClearClickedHandler() = 0;

protected:
	~EndTurnButton() {}
};

// The HUD allocates this as a 32-byte object when the end-turn button movie
// loads, passing the movie level and the button's clip name.
class EndTurnButtonImpl : public EndTurnButton
{
public:
	EndTurnButtonImpl(int level, const AsciiString &name);
	~EndTurnButtonImpl();

	virtual bool IsEnabled() const;
	virtual void DoSetEnabled(bool enabled);
	virtual void DoPlayAlertFlash();
	virtual void DoHaltAlertFlash();
	virtual const EndTurnButtonClickedHandlerRef &GetClickedHandler() const;
	virtual void SetClickedHandler(const EndTurnButtonClickedHandlerRef &handler);
	virtual void ClearClickedHandler();

	void OnClicked(const char *path);

private:
	int m_level;                                  // +0x04
	AsciiString m_name;                           // +0x08
	AptCommandMapAdder m_commands;                // +0x0C
	EndTurnButtonClickedHandlerRef m_onClicked;   // +0x18
	bool m_enabled;                               // +0x1C, starts true
};

typedef char EndTurnButtonImpl_size[(sizeof(EndTurnButtonImpl) == 0x20) ? 1 : -1];
}
