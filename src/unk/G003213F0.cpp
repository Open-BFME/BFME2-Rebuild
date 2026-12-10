// cl: /O1
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "GameClient/ControlBar.h"
#include "GameClient/GadgetStaticText.h"
#include "GameClient/GadgetProgressBar.h"
#include "GameClient/GameWindowManager.h"
#include "GameClient/WinInstanceData.h"
#include "GameClient/DisplayString.h"
#include "GameClient/DisplayStringManager.h"
#include "Common/UnicodeString.h"
#include "GameClient/KeyDefs.h"
#include "GameClient/Keyboard.h"
#include "GameClient/GadgetSlider.h"

// A focus message's second data word points at the caller's "focus accepted" flag.
static inline void acceptFocus(UnsignedInt mData2) { *(Bool *)mData2 = TRUE; }

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003213F0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x003213F0 size=77 name=?GadgetStaticTextInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetStaticTextInput(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	switch (msg)
	{
		case 0x15:
			switch (mData1)
			{
				case KEY_DOWN:
				case KEY_RIGHT:
				case KEY_TAB:
					// A static text should never be a tab stop, but guard against it.
					if (mData2 & KEY_STATE_DOWN)
						window->winNextTab();
					break;
				case KEY_UP:
				case KEY_LEFT:
					if (mData2 & KEY_STATE_DOWN)
						window->winPrevTab();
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
// FUNCTION: BFME2 0x0032143D size=87 name=?GadgetStaticTextSetFont@@YAXPAVGameWindow@@PAVGameFont@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetStaticTextSetFont(GameWindow *window, GameFont *font)
{
	TextData *textData = getTextData(window);
	DisplayString *displayString;

	// The window's own text and tooltip strings, then the static text's.
	displayString = window->winGetInstanceData()->getTextDisplayString();
	if (displayString)
		displayString->setFont(font);
	displayString = window->winGetInstanceData()->getTooltipDisplayString();
	if (displayString)
		displayString->setFont(font);

	if (textData)
	{
		displayString = textData->m_text;
		if (displayString)
			displayString->setFont(font);
	}
}
// FUNCTION: BFME2 0x00321494 size=190 name=?GadgetStaticTextSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetStaticTextSystem(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	switch (msg)
	{
		case 0x4001:
			if (mData1)
			{
				TextData *tData = getTextData(window);
				if (tData && tData->m_text)
					tData->m_text->setText(*(UnicodeString *)mData1);
			}
			break;
		case 0x4002:
		{
			TextData *tData = getTextData(window);
			if (tData && tData->m_text)
				*(UnicodeString *)mData2 = tData->m_text->getText();
			break;
		}
		case 1:
			break;
		case 2:
		{
			TextData *tData = getTextData(window);
			TheDisplayStringManager->freeDisplayString(tData->m_text);
			delete tData;
			break;
		}
		default:
			return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x00321552 size=71 name=?GadgetStaticTextSetText@@YAXPAVGameWindow@@VUnicodeString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetStaticTextSetText(GameWindow *window, UnicodeString text)
{
	if (!window)
		return;
	TheWindowManager->winSendSystemMsg(window, 0x4001, (unsigned int)&text, 0);
}
// FUNCTION: BFME2 0x00321599 size=54 name=?GadgetStaticTextGetText@@YA?AVUnicodeString@@PAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UnicodeString GadgetStaticTextGetText(GameWindow *window)
{
	if (!window)
		return UnicodeString::TheEmptyString;
	TextData *textData = getTextData(window);
	if (!textData)
		return UnicodeString::TheEmptyString;
	return textData->m_text->getText();
}
// FUNCTION: BFME2 0x003215CF size=44 name=?GadgetProgressBarSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetProgressBarSystem(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	switch (msg)
	{
		case 0x4033:
			if ((Int)mData1 >= 0 && (Int)mData1 <= 100)
				window->winSetUserData((void *)mData1);
			return MSG_HANDLED;
		default:
			return MSG_IGNORED;
	}
}
// FUNCTION: BFME2 0x003215FB size=37 name=?GadgetProgressBarSetProgress@@YAXPAVGameWindow@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetProgressBarSetProgress(GameWindow *window, Int progress)
{
	if (!window)
		return;
	TheWindowManager->winSendSystemMsg(window, 0x4033, progress, 0);
}
// FUNCTION: BFME2 0x00321620 size=656 name=?GadgetVerticalSliderInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetVerticalSliderInput(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	SliderData *s = getSliderData(window);
	WinInstanceData *instData = window->winGetInstanceData();

	switch (msg)
	{
		case 0x11:
			if (instData->m_style & 0x400)
			{
				instData->m_state |= 2;
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4006, (unsigned int)window, 0);
			}
			break;
		case 0x12:
			if (instData->m_style & 0x400)
			{
				instData->m_state &= ~2;
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4007, (unsigned int)window, 0);
			}
			break;
		case GWM_LEFT_DRAG:
			if (instData->m_style & 0x400)
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4000, (unsigned int)window, mData1);
			break;
		case GWM_LEFT_DOWN:
			break;
		case GWM_LEFT_UP:
		{
			Int x, y;
			Int mousey = mData1 >> 16;
			ICoord2D size, childSize, childCenter;
			GameWindow *child = window->winGetChild();
			Int pageClickSize, clickPos;

			window->winGetScreenPosition(&x, &y);
			window->winGetSize(&size.x, &size.y);
			child->winGetSize(&childSize.x, &childSize.y);
			child->winGetPosition(&childCenter.x, &childCenter.y);
			childCenter.x += childSize.x / 2;
			childCenter.y += childSize.y / 2;

			pageClickSize = size.y / 5;

			clickPos = mousey - y;
			if (clickPos >= childCenter.y)
			{
				clickPos = childCenter.y + pageClickSize;
				if (clickPos > mousey - y)
					clickPos = mousey - y;
			}
			else
			{
				clickPos = childCenter.y - pageClickSize;
				if (clickPos < mousey - y)
					clickPos = mousey - y;
			}

			if (clickPos > y + size.y - childSize.y / 2)
				clickPos = y + size.y - childSize.y / 2;
			if (clickPos < childSize.y / 2)
				clickPos = childSize.y / 2;

			child->winSetPosition(0, clickPos - childSize.y / 2);
			TheWindowManager->winSendSystemMsg(window, 0x4000, 0, mData1);
			break;
		}
		case 0x15:
		{
			switch (mData1)
			{
				case KEY_UP:
					if (mData2 & KEY_STATE_DOWN)
					{
						if (s->m_position < s->m_maxVal - 1)
						{
							GameWindow *child = window->winGetChild();

							s->m_position += 2;
							TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_position);
							child->winSetPosition(0, (Int)((s->m_maxVal - s->m_position) * s->m_numTicks));
						}
					}
					break;
				case KEY_DOWN:
					if (mData2 & KEY_STATE_DOWN)
					{
						if (s->m_position > s->m_minVal + 1)
						{
							GameWindow *child = window->winGetChild();

							s->m_position -= 2;
							TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_position);
							child->winSetPosition(0, (Int)((s->m_maxVal - s->m_position) * s->m_numTicks));
						}
					}
					break;
				case KEY_RIGHT:
				case KEY_TAB:
					if (mData2 & KEY_STATE_DOWN)
						window->winNextTab();
					break;
				case KEY_LEFT:
					if (mData2 & KEY_STATE_DOWN)
						window->winPrevTab();
					break;
				default:
					return MSG_IGNORED;
			}
			break;
		}
		default:
			return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x003218B0 size=672 name=?GadgetVerticalSliderSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetVerticalSliderSystem(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	SliderData *s = getSliderData(window);
	WinInstanceData *instData = window->winGetInstanceData();

	switch (msg)
	{
		case 0x4008:
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400F, (unsigned int)window, s->m_position);
			break;
		case 0x4000:
		{
			Int mousey = mData2 >> 16;
			Int x, y;
			ICoord2D size, childSize, childPos;
			GameWindow *child = window->winGetChild();

			window->winGetScreenPosition(&x, &y);
			window->winGetSize(&size.x, &size.y);
			child->winGetSize(&childSize.x, &childSize.y);
			child->winGetScreenPosition(&childPos.x, &childPos.y);

			if (mousey > y + size.y)
			{
				TheWindowManager->winSendSystemMsg(window, 0x400D, s->m_minVal, 0);
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_minVal);
				break;
			}
			else if (mousey < y)
			{
				TheWindowManager->winSendSystemMsg(window, 0x400D, s->m_maxVal, 0);
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_maxVal);
				break;
			}

			if (childPos.y <= y)
			{
				child->winSetPosition(0, 0);
				s->m_position = s->m_maxVal;
			}
			else if (childPos.y >= y + size.y - childSize.y)
			{
				child->winSetPosition(0, size.y - childSize.y);
				s->m_position = s->m_minVal;
			}
			else
			{
				Int delta = childPos.y - y;
				s->m_position = (Int)(delta / s->m_numTicks);
				if (s->m_position > s->m_maxVal)
					s->m_position = s->m_maxVal;
				s->m_position = s->m_maxVal - s->m_position;
			}

			TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_position);
			break;
		}
		case 0x400D:
		{
			Int newPos = (Int)mData1;
			GameWindow *child = window->winGetChild();

			if (newPos < s->m_minVal || newPos > s->m_maxVal)
				break;

			s->m_position = newPos;
			newPos = (Int)((s->m_maxVal - newPos) * s->m_numTicks);
			child->winSetPosition(0, newPos);
			break;
		}
		case 0x400E:
		{
			Int newPos;
			ICoord2D size;
			GameWindow *child = window->winGetChild();

			window->winGetSize(&size.x, &size.y);

			s->m_minVal = (Int)mData1;
			s->m_maxVal = (Int)mData2;
			s->m_numTicks = (Real)(size.y - 16) / (Real)(s->m_maxVal - s->m_minVal);
			s->m_position = s->m_minVal;

			newPos = (Int)((s->m_maxVal - s->m_minVal) * s->m_numTicks);
			child->winSetPosition(0, newPos);
			break;
		}
		case GWM_CREATE:
			break;
		case 2:
			delete getSliderData(window);
			break;
		case 0x17:
			if (mData1 == 0)
				instData->m_state &= ~2;
			else
				instData->m_state |= 2;
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4003, mData1, window->winGetWindowId());
			acceptFocus(mData2);
			break;
		case 0x4004:
		{
			Int width = (Int)mData1;
			GameWindow *thumb = window->winGetChild();

			if (thumb)
			{
				thumb->winSetSize(width, 16);
				thumb->winSetPosition(0, (Int)((s->m_maxVal - s->m_position) * s->m_numTicks));
			}
			break;
		}
		default:
			return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x00321B50 size=780 name=?GadgetHorizontalSliderInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetHorizontalSliderInput(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	SliderData *s = getSliderData(window);
	WinInstanceData *instData = window->winGetInstanceData();
	MarkerPos size, childSize, childCenter;

	window->winGetSize(&size.x, &size.y);

	switch (msg)
	{
		case 0x11:
			if (instData->m_style & 0x400)
			{
				instData->m_state |= 2;
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4006, (unsigned int)window, 0);
			}
			// The thumb button lights up together with the slider.
			if (window->winGetChild() && (window->winGetChild()->winGetStyle() & 1))
			{
				WinInstanceData *instDataChild = window->winGetChild()->winGetInstanceData();
				instDataChild->m_state |= 2;
			}
			break;
		case 0x12:
			if (instData->m_style & 0x400)
			{
				instData->m_state &= ~2;
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4007, (unsigned int)window, 0);
			}
			if (window->winGetChild() && (window->winGetChild()->winGetStyle() & 1))
			{
				WinInstanceData *instDataChild = window->winGetChild()->winGetInstanceData();
				instDataChild->m_state &= ~2;
			}
			break;
		case GWM_LEFT_DRAG:
			if (instData->m_style & 0x400)
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4000, (unsigned int)window, mData1);
			break;
		case GWM_LEFT_DOWN:
			break;
		case GWM_LEFT_UP:
		{
			Int x, y;
			Int mousex = mData1 & 0xFFFF;
			GameWindow *child = window->winGetChild();
			Int pageClickSize, clickPos;

			window->winGetScreenPosition(&x, &y);
			child->winGetSize(&childSize.x, &childSize.y);
			child->winGetPosition(&childCenter.x, &childCenter.y);
			childCenter.x += childSize.x / 2;
			childCenter.y += childSize.y / 2;

			// A click beside the thumb moves it by at most this much.
			pageClickSize = size.x / 5;

			clickPos = mousex - x;
			if (clickPos >= childCenter.x)
			{
				clickPos = childCenter.x + pageClickSize;
				if (clickPos > mousex - x)
					clickPos = mousex - x;
			}
			else
			{
				clickPos = childCenter.x - pageClickSize;
				if (clickPos < mousex - x)
					clickPos = mousex - x;
			}

			// The clamp really does use the height here; retail kept Zero Hour's slip.
			if (clickPos > x - childSize.x / 2 + size.x)
				clickPos = x - childSize.x / 2 + size.y;
			if (clickPos < childSize.x / 2)
				clickPos = childSize.x / 2;

			child->winSetPosition(clickPos - childSize.x / 2, 0);
			TheWindowManager->winSendSystemMsg(window, 0x4000, 0, mData1);
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4010, (unsigned int)window, 0);
			break;
		}
		case 0x15:
		{
			switch (mData1)
			{
				case KEY_RIGHT:
					if (mData2 & KEY_STATE_DOWN)
					{
						if (s->m_position > s->m_minVal + 1)
						{
							GameWindow *child = window->winGetChild();

							s->m_position -= 2;
							child->winSetPosition((Int)((s->m_position - s->m_minVal) * s->m_numTicks), 0);
							TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_position);
						}
					}
					break;
				case KEY_LEFT:
					if (mData2 & KEY_STATE_DOWN)
					{
						if (s->m_position < s->m_maxVal - 1)
						{
							GameWindow *child = window->winGetChild();

							s->m_position += 2;
							child->winSetPosition((Int)((s->m_position - s->m_minVal) * s->m_numTicks), 0);
							TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_position);
						}
					}
					break;
				case KEY_TAB:
					if (mData2 & KEY_STATE_DOWN)
					{
						if (TheKeyboard->getModifierFlags() & KEY_STATE_LSHIFT)
							TheWindowManager->winPrevTab(window);
						else
							TheWindowManager->winNextTab(window);
					}
					break;
				default:
					return MSG_IGNORED;
			}
			break;
		}
		default:
			return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x00321E5C size=779 name=?GadgetHorizontalSliderSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetHorizontalSliderSystem(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	SliderData *s = getSliderData(window);
	WinInstanceData *instData = window->winGetInstanceData();
	MarkerPos size, childSize, childCenter, childRelativePos;

	window->winGetSize(&size.x, &size.y);

	switch (msg)
	{
		case 0x4008:
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4010, (unsigned int)window, 0);
			break;
		case 0x4000:
		{
			Int mousex = mData2 & 0xFFFF;
			Int x, y, delta;
			GameWindow *child = window->winGetChild();

			window->winGetScreenPosition(&x, &y);
			child->winGetSize(&childSize.x, &childSize.y);
			child->winGetScreenPosition(&childCenter.x, &childCenter.y);
			child->winGetPosition(&childRelativePos.x, &childRelativePos.y);
			childCenter.x += childSize.x / 2;
			childCenter.y += childSize.y / 2;

			// Dragging past either end pins the thumb to that end.
			if (mousex > size.x + x)
			{
				TheWindowManager->winSendSystemMsg(window, 0x400D, s->m_maxVal, 0);
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_maxVal);
				break;
			}
			else if (mousex < x)
			{
				TheWindowManager->winSendSystemMsg(window, 0x400D, s->m_minVal, 0);
				TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_minVal);
				break;
			}

			if (childCenter.x < x + childSize.x / 2)
			{
				child->winSetPosition(0, 0);
				s->m_position = s->m_minVal;
			}
			else if (childCenter.x >= x - childSize.x / 2 + size.x)
			{
				child->winSetPosition(size.x - childSize.x, 0);
				s->m_position = s->m_maxVal;
			}
			else
			{
				delta = childCenter.x - childSize.x / 2 - x;
				s->m_position = (Int)(delta / s->m_numTicks) + s->m_minVal;
				if (s->m_position > s->m_maxVal)
					s->m_position = s->m_maxVal;
				if (s->m_position < s->m_minVal)
					s->m_position = s->m_minVal;
			}

			TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x400C, (unsigned int)window, s->m_position);
			break;
		}
		case 0x400D:
		{
			Int newPos = (Int)mData1;
			GameWindow *child = window->winGetChild();

			if (newPos < s->m_minVal || newPos > s->m_maxVal)
				break;

			s->m_position = newPos;
			newPos = (Int)((newPos - s->m_minVal) * s->m_numTicks);
			child->winSetPosition(newPos, 0);
			break;
		}
		case 0x400E:
		{
			MarkerPos size;
			GameWindow *child = window->winGetChild();

			window->winGetSize(&size.x, &size.y);

			s->m_minVal = (Int)mData1;
			s->m_maxVal = (Int)mData2;
			s->m_numTicks = (Real)(size.x - 13) / (Real)(s->m_maxVal - s->m_minVal);
			s->m_position = s->m_minVal;

			child->winSetPosition(0, 0);
			break;
		}
		case GWM_CREATE:
			break;
		case 2:
			delete getSliderData(window);
			break;
		case 0x17:
			if (mData1 == 0)
				instData->m_state &= ~2;
			else
				instData->m_state |= 2;
			TheWindowManager->winSendSystemMsg(window->winGetOwner(), 0x4003, mData1, window->winGetWindowId());
			acceptFocus(mData2);
			break;
		case 0x4004:
		{
			Int width = (Int)mData1;
			Int height = (Int)mData2;

			s->m_numTicks = (Real)(width - 13) / (Real)(s->m_maxVal - s->m_minVal);

			GameWindow *thumb = window->winGetChild();
			if (thumb)
				thumb->winSetSize(13, height);
			break;
		}
		default:
			return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
