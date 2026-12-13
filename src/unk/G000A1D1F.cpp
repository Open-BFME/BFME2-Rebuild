// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000A1D1F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/UnicodeString.h"
#include "GameClient/ControlBar.h"
#include "GameClient/Display.h"
#include "GameClient/GadgetSlider.h"
#include "GameClient/GameWindow.h"
#include "GameClient/GameWindowManager.h"
#include "GameClient/Image.h"
#include "GameClient/WinInstanceData.h"

enum { WIN_STATUS_UNSCALED = 0x08000000 };
enum { WIN_STATE_HILITED = 0x00000002 };
// FUNCTION: BFME2 0x000A1D1F size=997 name=?W3DGadgetHorizontalSliderImageDrawB@@YAXPAVGameWindow@@PAVWinInstanceData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void W3DGadgetHorizontalSliderImageDrawB(GameWindow *window, WinInstanceData *instData)
{
	MarkerPos origin, size;

	window->winGetScreenPosition(&origin.x, &origin.y);
	window->winGetSize(&size.x, &size.y);

	SliderData *s = getSliderData(window);

	float xMulti = 1.0f;
	float yMulti = 1.0f;
	if ((window->winGetStatus() & WIN_STATUS_UNSCALED) == 0)
	{
		xMulti = (float)TheDisplay->getWidth();
		xMulti *= 0.00125f;
		yMulti = (float)TheDisplay->getHeight();
		yMulti *= 0.0016666667f;
	}

	int xOffset = instData->m_imageOffset.x;
	int yOffset = instData->m_imageOffset.y;
	UnicodeString text, line;
	text.format(L"mult:%g/%g, img offset:%d,%d", xMulti, yMulti, xOffset, yOffset);
	line.format(L"\norigin: %d,%d size:%d,%d", origin.x, origin.y, size.x, size.y);
	text += line;
	line.format(L"\ns= %d <--> %d, numTicks=%g, pos = %d", s->m_minVal, s->m_maxVal, s->m_numTicks, s->m_position);
	text += line;

	int state = instData->m_state;
	if (state & WIN_STATE_HILITED)
	{
		const Image *highlightSquare = window->m_instData.m_hiliteDrawData[0].image;
		MarkerPos backgroundStart, backgroundEnd;
		backgroundStart.x = (int)(origin.x - highlightSquare->getImageWidth() * xMulti * 0.5f);
		backgroundStart.y = (int)(highlightSquare->getImageHeight() * yMulti * 0.33333334f + origin.y);
		backgroundEnd.y = (int)(highlightSquare->getImageHeight() * yMulti + backgroundStart.y);
		backgroundEnd.x = (int)(highlightSquare->getImageWidth() * xMulti + backgroundStart.x);
		line.format(L"\nHighlighted: (%d,%d) -> (%d,%d), step %d/%g, full %d/%d", backgroundStart.x, backgroundStart.y, backgroundEnd.x, backgroundEnd.y,
			highlightSquare->getImageWidth(), highlightSquare->getImageWidth() * xMulti, origin.x, size.x);
		text += line;
		while (backgroundStart.x < origin.x + size.x)
		{
			TheWindowManager->winDrawImage(highlightSquare, backgroundStart.x, backgroundStart.y, backgroundEnd.x, backgroundEnd.y, -1);
			backgroundStart.x = backgroundEnd.x;
			backgroundEnd.x = (int)(highlightSquare->getImageWidth() * xMulti + backgroundStart.x);
		}
		line.format(L"\n  bsX = %d, beX = %d (%d < %d+%d or %d?)", backgroundStart.x, backgroundEnd.x, backgroundStart.x, origin.x, size.x, origin.x + size.x);
		text += line;
	}

	const Image *fillSquare = window->m_instData.m_disabledDrawData[0].image;
	MarkerPos start, end;
	start.x = origin.x;
	start.y = origin.y;
	end.y = (int)(fillSquare->getImageHeight() * yMulti + start.y);
	end.x = (int)(fillSquare->getImageWidth() * xMulti + start.x);
	line.format(L"\ntop: start=%d,%d, end=%d,%d", start.x, start.y, end.x, end.y);
	text += line;

	while (start.x <= origin.x + (s->m_position - s->m_minVal) * s->m_numTicks && end.x < origin.x + size.x && s->m_position != s->m_minVal)
	{
		TheWindowManager->winDrawImage(fillSquare, start.x, start.y, end.x, end.y, -1);
		start.x = end.x + 2;
		end.x = (int)(fillSquare->getImageWidth() * xMulti + start.x);
	}

	const Image *blankSquare = window->m_instData.m_disabledDrawData[1].image;
	end.x = (int)(blankSquare->getImageWidth() * xMulti + start.x);
	while (end.x < origin.x + size.x)
	{
		TheWindowManager->winDrawImage(blankSquare, start.x, start.y, end.x, end.y, -1);
		start.x = end.x + 2;
		end.x = (int)(blankSquare->getImageWidth() * xMulti + start.x);
	}

	instData->setTooltipText(text);
}
// FUNCTION: BFME2 0x000A2104 size=7 name=?get@Rva000A2104DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000A210B size=7 name=?rva000A210B@Rva000A210BOwner@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000A2112 size=11 name=?get@Rva000A2112@@QBEIXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000A211D size=11 name=?get@Rva000A211D@@QBEIXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000A2128 size=15 name=?readNestedUserData@Rva000A2128@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
