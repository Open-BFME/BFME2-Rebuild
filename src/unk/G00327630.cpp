// cl: /O1
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "Common/UnicodeString.h"
#include "GameClient/BfmeAptGameWindow.h"
#include "GameClient/GadgetCheckBox.h"
#include "GameClient/GadgetRadioButton.h"
#include "GameClient/GameWindow.h"
#include "GameClient/GameWindowManager.h"
#include "GameClient/KeyDefs.h"
#include "GameClient/Keyboard.h"
#include "GameClient/WinInstanceData.h"

enum
{
	GWM_MOUSE_ENTERING = 17,
	GWM_MOUSE_LEAVING = 18,
	GWM_CHAR = 21,
	GGM_LEFT_DRAG = 0x4000,
	GBM_MOUSE_ENTERING = 0x4006,
	GBM_MOUSE_LEAVING = 0x4007,
	GBM_SELECTED = 0x4008,
	GBM_SELECTED_RIGHT = 0x4009,
	GWS_MOUSE_TRACK = 0x400,
	WIN_STATE_HILITED = 0x2,
	WIN_STATE_SELECTED = 0x4
};

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00327630 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00327630 size=396 name=?GadgetRadioButtonInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void unselectOtherRadioOfGroup(int group, int screen, GameWindow *except);

WindowMsgHandledType GadgetRadioButtonInput(GameWindow *window, unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	WinInstanceData *instData = window->winGetInstanceData();
	switch (msg)
	{
	case GWM_MOUSE_ENTERING:
		if (instData->m_style & GWS_MOUSE_TRACK)
		{
			instData->m_state |= WIN_STATE_HILITED;
			TheWindowManager->winSendSystemMsg(instData->m_owner, GBM_MOUSE_ENTERING, (unsigned int)window, mData1);
		}
		break;
	case GWM_MOUSE_LEAVING:
		if (instData->m_style & GWS_MOUSE_TRACK)
		{
			instData->m_state &= ~WIN_STATE_HILITED;
			TheWindowManager->winSendSystemMsg(instData->m_owner, GBM_MOUSE_LEAVING, (unsigned int)window, mData1);
		}
		break;
	case GWM_LEFT_DRAG:
		TheWindowManager->winSendSystemMsg(instData->m_owner, GGM_LEFT_DRAG, (unsigned int)window, mData1);
		break;
	case GWM_LEFT_DOWN:
		break;
	case GWM_LEFT_UP:
		if ((instData->m_state & WIN_STATE_SELECTED) == 0)
		{
			RadioButtonData *radioData = getRadioButtonData(window);
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), GBM_SELECTED, (unsigned int)window, mData1);
			if (radioData->m_group != 0)
				unselectOtherRadioOfGroup(radioData->m_group, radioData->m_unk0x00, window);
			instData->m_state |= WIN_STATE_SELECTED;
		}
		else if ((instData->m_state & WIN_STATE_HILITED) == 0)
		{
			// An up click that did not start on this button is not for it.
			return MSG_IGNORED;
		}
		break;
	case GWM_CHAR:
		switch (mData1)
		{
		case KEY_ENTER:
		case KEY_SPACE:
			if (mData2 & KEY_STATE_DOWN)
			{
				if ((instData->m_state & WIN_STATE_SELECTED) == 0)
				{
					RadioButtonData *radioData = getRadioButtonData(window);
					TheWindowManager->winSendSystemMsg(window->winGetOwner(), GBM_SELECTED, (unsigned int)window, mData1);
					if (radioData->m_group != 0)
						unselectOtherRadioOfGroup(radioData->m_group, radioData->m_unk0x00, window);
					instData->m_state |= WIN_STATE_SELECTED;
				}
			}
			break;
		case KEY_TAB:
			if (mData2 & KEY_STATE_DOWN)
			{
				if (TheKeyboard->m_modifiers & KEY_STATE_LSHIFT)
					TheWindowManager->winPrevTab(window);
				else
					TheWindowManager->winNextTab(window);
			}
			break;
		default:
			return MSG_IGNORED;
		}
		break;
	default:
		return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x003277BC size=23 name=?GadgetRadioSetGroup@@YAXPAVGameWindow@@HH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetRadioSetGroup(GameWindow *window, int group, int screen)
{
	RadioButtonData *radioData = getRadioButtonData(window);
	radioData->m_group = group;
	radioData->m_unk0x00 = screen;
}
// FUNCTION: BFME2 0x003277D3 size=38 name=?GadgetRadioSetSelection@@YAXPAVGameWindow@@_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetRadioSetSelection(GameWindow *window, bool sendMsg)
{
	if (window == NULL)
		return;
	TheWindowManager->winSendSystemMsg(window, 0x400A, (unsigned int)&sendMsg, 0);
}
enum
{
	GWM_DESTROY = 2,
	GWM_INPUT_FOCUS = 23,
	GGM_SET_LABEL = 0x4001,
	GGM_FOCUS_CHANGE = 0x4003,
	GBM_SET_SELECTION = 0x400A
};

// FUNCTION: BFME2 0x003277F9 size=248 name=?GadgetRadioButtonSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetRadioButtonSystem(GameWindow *window, unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	WinInstanceData *instData = window->winGetInstanceData();
	switch (msg)
	{
	case GBM_SET_SELECTION:
		if ((instData->m_state & WIN_STATE_SELECTED) == 0)
		{
			if (mData1)
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), GBM_SELECTED, (unsigned int)window, 0);
			RadioButtonData *radioData = getRadioButtonData(window);
			if (radioData->m_group != 0)
				unselectOtherRadioOfGroup(radioData->m_group, radioData->m_unk0x00, window);
			instData->m_state |= WIN_STATE_SELECTED;
		}
		break;
	case GGM_SET_LABEL:
	{
		WindowMsgReply label;
		label.data = mData1;
		window->winSetText(*label.text);
		break;
	}
	case GWM_CREATE:
		break;
	case GWM_DESTROY:
		delete getRadioButtonData(window);
		break;
	case GWM_INPUT_FOCUS:
	{
		if (mData1 == 0)
			instData->m_state &= ~WIN_STATE_HILITED;
		TheWindowManager->winSendSystemMsg(window->winGetOwner(), GGM_FOCUS_CHANGE, mData1, window->winGetWindowId());
		WindowMsgReply reply;
		reply.data = mData2;
		*reply.takesFocus = true;
		break;
	}
	default:
		return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x003278F1 size=71 name=?GadgetRadioSetText@@YAXPAVGameWindow@@VUnicodeString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetRadioSetText(GameWindow *window, UnicodeString text)
{
	if (window == NULL)
		return;
	TheWindowManager->winSendSystemMsg(window, 0x4001, (unsigned int)&text, 0);
}
// FUNCTION: BFME2 0x00327938 size=438 name=?GadgetCheckBoxInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void PlaySound(const char *name);

WindowMsgHandledType GadgetCheckBoxInput(GameWindow *window, unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	WinInstanceData *instData = window->winGetInstanceData();
	switch (msg)
	{
	case GWM_MOUSE_ENTERING:
		if (instData->m_style & GWS_MOUSE_TRACK)
		{
			instData->m_state |= WIN_STATE_HILITED;
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), GBM_MOUSE_ENTERING, (unsigned int)window, mData1);
			PlaySound("Gui_ShellMapMouseOver");
		}
		break;
	case GWM_MOUSE_LEAVING:
		if (instData->m_style & GWS_MOUSE_TRACK)
		{
			instData->m_state &= ~WIN_STATE_HILITED;
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), GBM_MOUSE_LEAVING, (unsigned int)window, mData1);
			PlaySound("Gui_ShellMapMouseOut");
		}
		break;
	case GWM_LEFT_DRAG:
		TheWindowManager->winSendSystemMsg(window->winGetOwner(), GGM_LEFT_DRAG, (unsigned int)window, mData1);
		break;
	case GWM_LEFT_DOWN:
		break;
	case GWM_LEFT_UP:
		// An up click on a check box that is not highlighted was not meant for it.
		if ((instData->m_state & WIN_STATE_HILITED) == 0)
			return MSG_IGNORED;
		instData->m_state ^= WIN_STATE_SELECTED;
		TheWindowManager->winSendSystemMsg(window->winGetOwner(), GBM_SELECTED, (unsigned int)window, mData1);
		PlaySound("Gui_ShellMapSelect");
		break;
	case GWM_RIGHT_DOWN:
		break;
	case GWM_RIGHT_UP:
		if ((instData->m_state & WIN_STATE_SELECTED) == 0)
			return MSG_IGNORED;
		TheWindowManager->winSendSystemMsg(instData->m_owner, GBM_SELECTED_RIGHT, (unsigned int)window, mData1);
		instData->m_state &= ~WIN_STATE_SELECTED;
		break;
	case GWM_CHAR:
		switch (mData1)
		{
		case KEY_ENTER:
		case KEY_SPACE:
			if (mData2 & KEY_STATE_DOWN)
			{
				instData->m_state ^= WIN_STATE_SELECTED;
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), GBM_SELECTED, (unsigned int)window, 0);
			}
			break;
		case KEY_TAB:
			if (mData2 & KEY_STATE_DOWN)
			{
				if (TheKeyboard->m_modifiers & KEY_STATE_LSHIFT)
					TheWindowManager->winPrevTab(window);
				else
					TheWindowManager->winNextTab(window);
			}
			break;
		default:
			return MSG_IGNORED;
		}
		break;
	default:
		return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x00327AEE size=69 name=?GadgetCheckBoxSetChecked@@YAXPAVGameWindow@@_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetCheckBoxSetChecked(GameWindow *window, bool isChecked)
{
	WinInstanceData *instData = window->winGetInstanceData();
	if (isChecked)
		instData->m_state |= 0x4;
	else
		instData->m_state &= ~0x4;
	TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4008, (unsigned int)window, 0);
}
// FUNCTION: BFME2 0x00327B33 size=19 name=?GadgetCheckBoxIsChecked@@YA_NPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool GadgetCheckBoxIsChecked(GameWindow *window)
{
	WinInstanceData *instData = window->winGetInstanceData();
	return (instData->m_state & 0x4) != 0;
}
// FUNCTION: BFME2 0x00327B46 size=142 name=?GadgetCheckBoxSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetCheckBoxSystem(GameWindow *window, unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	WinInstanceData *instData = window->winGetInstanceData();
	switch (msg)
	{
	case GGM_SET_LABEL:
	{
		WindowMsgReply label;
		label.data = mData1;
		window->winSetText(*label.text);
		break;
	}
	case GWM_CREATE:
		break;
	case GWM_DESTROY:
		break;
	case GWM_INPUT_FOCUS:
	{
		if (mData1 == 0)
			instData->m_state &= ~WIN_STATE_HILITED;
		else
			instData->m_state |= WIN_STATE_HILITED;
		TheWindowManager->winSendSystemMsg(window->winGetOwner(), GGM_FOCUS_CHANGE, mData1, window->winGetWindowId());
		WindowMsgReply reply;
		reply.data = mData2;
		*reply.takesFocus = mData1 != 0;
		break;
	}
	default:
		return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x00327BD4 size=71 name=?GadgetCheckBoxSetText@@YAXPAVGameWindow@@VUnicodeString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetCheckBoxSetText(GameWindow *window, UnicodeString text)
{
	if (window == NULL)
		return;
	TheWindowManager->winSendSystemMsg(window, 0x4001, (unsigned int)&text, 0);
}
