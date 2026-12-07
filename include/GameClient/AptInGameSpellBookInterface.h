#pragma once

#include "Common/AsciiString.h"

class CommandButton;

class AptInGameSpellBookInterface
{
public:
	class Impl;
};

class AptInGameSpellBookInterface::Impl
{
public:
	enum { BUTTON_COUNT = 24 };

	void OnButtonPressed(const char *name);
	void SetButtonState(int index, int state);
	static AsciiString GetButtonImageTargetName(int index);

private:
	struct Button
	{
		const CommandButton *m_command;
		int m_state;
		int m_unknown08[3];
	};

	int m_unknown00;
	int m_level;
	AsciiString m_name;
	int m_unknown0C[17];
	Button m_buttons[BUTTON_COUNT];
};
