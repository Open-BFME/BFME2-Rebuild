// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00427810 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GameWindow.h"
#include "GameClient/GameWindowManager.h"
#include "GameClient/DisplayString.h"
#include "GameClient/DisplayStringManager.h"
#include "Common/VersionBlock.h"

enum { GWM_DESTROY = 2 };
enum { WIN_STATUS_ENABLED = 0x00000008 };
enum { WIN_STATE_HILITED = 0x00000002 };
enum { WIN_COLOR_UNDEFINED = 0x00FFFFFF };

static DisplayString *Dstring = NULL;

// FUNCTION: BFME2 0x00427810 size=72 name=?IMECandidateWindowSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType IMECandidateWindowSystem(GameWindow *window, unsigned int msg,
	unsigned int mData1, unsigned int mData2)
{
	switch (msg)
	{
		case GWM_CREATE:
			if (Dstring == NULL)
			{
				Dstring = TheDisplayStringManager->newDisplayString();
			}
			break;

		case GWM_DESTROY:
			if (Dstring != NULL)
			{
				TheDisplayStringManager->freeDisplayString(Dstring);
				Dstring = NULL;
			}
			break;

		default:
			return MSG_IGNORED;
	}
	return MSG_HANDLED;
}

// FUNCTION: BFME2 0x00427858 size=222 name=?IMECandidateMainDraw@@YAXPAVGameWindow@@PAVWinInstanceData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void IMECandidateMainDraw(GameWindow *window, WinInstanceData *instData)
{
	ICoord2D origin, size;
	int backColor, backBorder;
	float borderWidth = 1.0f;

	window->winGetScreenPosition(&origin.x, &origin.y);
	window->winGetSize(&size.x, &size.y);

	if ((window->winGetStatus() & WIN_STATUS_ENABLED) == 0)
	{
		backColor = window->m_instData.m_disabledDrawData[0].color;
		backBorder = window->m_instData.m_disabledDrawData[0].borderColor;
	}
	else if (instData->m_state & WIN_STATE_HILITED)
	{
		backColor = window->m_instData.m_hiliteDrawData[0].color;
		backBorder = window->m_instData.m_hiliteDrawData[0].borderColor;
	}
	else
	{
		backColor = window->m_instData.m_enabledDrawData[0].color;
		backBorder = window->m_instData.m_enabledDrawData[0].borderColor;
	}

	if (backBorder != WIN_COLOR_UNDEFINED)
	{
		ICoord2D start, end;
		start.x = origin.x;
		start.y = origin.y;
		end.x = start.x + size.x;
		end.y = start.y + size.y;
		TheWindowManager->winOpenRect(backBorder, borderWidth, start.x, start.y, end.x, end.y);
	}

	if (backColor != WIN_COLOR_UNDEFINED)
	{
		ICoord2D start, end;
		start.x = origin.x + 1;
		start.y = origin.y + 1;
		end.x = start.x + size.x - 2;
		end.y = start.y + size.y - 2;
		TheWindowManager->winFillRect(backColor, 0, start.x, start.y, end.x, end.y);
	}
}

// FUNCTION: BFME2 0x00427936 size=739 name=?IMECandidateTextAreaDraw@@YAXPAVGameWindow@@PAVWinInstanceData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00427C19 size=19 name=?Rva00427C19@@YAHABURva00427C19Cursor@@0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00427C19(const Rva00427C19Cursor &first, const Rva00427C19Cursor &second)
{
	return second.entry - first.entry;
}
