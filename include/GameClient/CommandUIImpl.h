#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

class Rva005C3932;
class Rva005D2462;

namespace StrategicHUD
{
// The campaign map's six command buttons, as the Palantir sees them. Its own
// table is five pure-call slots, which the implementation's destructor
// restores on the way out.
class CommandUI
{
public:
	virtual int HasButtonCommand(int index) = 0;
	virtual void SetButtonCommand(int index, const AptRef<AptCommandMap> &command) = 0;
	virtual void ClearButton(int index) = 0;
	virtual void ClearAllButtons() = 0;
	virtual void DoFlashButton(int index, float seconds) = 0;

protected:
	~CommandUI() {}
};

// Built when the Palantir's command movie loads; one slot per button.
class CommandUIImpl : public CommandUI
{
public:
	class ButtonSubMenu;

	CommandUIImpl(int level, const AsciiString &name);
	~CommandUIImpl();

	virtual int HasButtonCommand(int index);
	virtual void SetButtonCommand(int index, const AptRef<AptCommandMap> &command);
	virtual void ClearButton(int index);
	virtual void ClearAllButtons();
	virtual void DoFlashButton(int index, float seconds);

	void Update();
	void OnButtonFrameLoaded(const char *path);
	void OnSubMenuLoaded(const char *path);
	void OnToggleFlashLoaded(const char *path);

private:
	// The three clip pointers own their objects; Update hands the pending
	// command to the button frame and keeps the result as the live command.
	struct ButtonSlot
	{
		Rva005D2462 *m_frame;                    // +0x00
		ButtonSubMenu *m_subMenu;                // +0x04
		Rva005C3932 *m_toggleFlash;              // +0x08
		AptRef<AptCommandMap> m_pendingCommand;  // +0x0C
		AptRef<AptCommandMap> m_command;         // +0x10
		unsigned int m_flashStartTime;           // +0x14, timeGetTime
		int m_flashDuration;                     // +0x18, milliseconds; zero when not flashing
	};

	int m_level;                 // +0x04
	AsciiString m_name;          // +0x08
	AptCommandMapAdder m_commands;  // +0x0C
	int m_openSubMenu;           // +0x18, starts at -1
	ButtonSlot m_buttons[6];     // +0x1C
};

typedef char CommandUIImpl_size[(sizeof(CommandUIImpl) == 0xC4) ? 1 : -1];
}
