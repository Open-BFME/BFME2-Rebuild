// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00326F9B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GadgetListBox.h"
#include "GameClient/GadgetTabControl.h"
#include "GameClient/GameWindowManager.h"
#include "Common/UnicodeString.h"

void Rva00326F9BSet(GameWindow *listbox, const int **selections);

// FUNCTION: BFME2 0x00326F9B size=33 name=?Rva00326F9BSet@@YAXPAVGameWindow@@PAPBH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00326F9BSet(GameWindow *listbox, const int **selections)
{
	if (selections[0] != selections[1])
		GadgetListBoxSetSelected(listbox, selections[0], selections[1] - selections[0]);
}

// FUNCTION: BFME2 0x00326FBC size=184 name=?GadgetListBoxGetTextAndColor@@YA?AVUnicodeString@@PAVGameWindow@@PAHHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UnicodeString GadgetListBoxGetTextAndColor(GameWindow *listbox, int *color, int row, int column)
{
	*color = 0;
	if (listbox == NULL || row == -1 || column == -1)
		return UnicodeString::TheEmptyString;

	if ((listbox->winGetStyle() & 0x20) == 0)
		return UnicodeString::TheEmptyString;

	TextAndColor tAndC;
	GadgetListBoxItemKey pos;
	pos.m_first = column;
	pos.m_second = row;
	TheWindowManager->winSendSystemMsg(listbox, 0x401a, (unsigned int)&pos, (unsigned int)&tAndC);
	*color = tAndC.color;
	return tAndC.string;
}

// FUNCTION: BFME2 0x00327074 size=37 name=?GadgetListBoxGetText@@YA?AVUnicodeString@@PAVGameWindow@@HH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UnicodeString GadgetListBoxGetText(GameWindow *listbox, int row, int column)
{
	int color = 0;
	return GadgetListBoxGetTextAndColor(listbox, &color, row, column);
}

// FUNCTION: BFME2 0x00327099 size=320 name=?GadgetTabControlComputeTabRegion@@YAXPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetTabControlComputeTabRegion(GameWindow *tabControl)
{
	int winWidth, winHeight;
	tabControl->winGetSize(&winWidth, &winHeight);

	TabControlData *tabData = getTabControlData(tabControl);

	int horzOffset = 0, vertOffset = 0;
	if (tabData->m_tabEdge == TP_TOP_SIDE || tabData->m_tabEdge == TP_BOTTOM_SIDE) {
		if (tabData->m_tabOrientation == TP_CENTER) {
			horzOffset = winWidth - (2 * tabData->m_paneBorder) - (tabData->m_tabCount * tabData->m_tabWidth);
			horzOffset /= 2;
		} else if (tabData->m_tabOrientation == TP_BOTTOMRIGHT) {
			horzOffset = winWidth - (2 * tabData->m_paneBorder) - (tabData->m_tabCount * tabData->m_tabWidth);
		} else if (tabData->m_tabOrientation == TP_TOPLEFT) {
			horzOffset = 0;
		}
	} else {
		if (tabData->m_tabOrientation == TP_CENTER) {
			vertOffset = winHeight - (2 * tabData->m_paneBorder) - (tabData->m_tabCount * tabData->m_tabHeight);
			vertOffset /= 2;
		} else if (tabData->m_tabOrientation == TP_BOTTOMRIGHT) {
			vertOffset = winHeight - (2 * tabData->m_paneBorder) - (tabData->m_tabCount * tabData->m_tabHeight);
		} else if (tabData->m_tabOrientation == TP_TOPLEFT) {
			vertOffset = 0;
		}
	}

	if (tabData->m_tabEdge == TP_TOP_SIDE) {
		tabData->m_tabsTopLimit = tabData->m_paneBorder;
		tabData->m_tabsBottomLimit = tabData->m_paneBorder + tabData->m_tabHeight;
		tabData->m_tabsLeftLimit = tabData->m_paneBorder + horzOffset;
		tabData->m_tabsRightLimit = tabData->m_paneBorder + horzOffset + (tabData->m_tabWidth * tabData->m_tabCount);
	} else if (tabData->m_tabEdge == TP_BOTTOM_SIDE) {
		tabData->m_tabsTopLimit = winHeight - tabData->m_paneBorder - tabData->m_tabHeight;
		tabData->m_tabsBottomLimit = winHeight - tabData->m_paneBorder;
		tabData->m_tabsLeftLimit = tabData->m_paneBorder + horzOffset;
		tabData->m_tabsRightLimit = tabData->m_paneBorder + horzOffset + (tabData->m_tabWidth * tabData->m_tabCount);
	} else if (tabData->m_tabEdge == TP_RIGHT_SIDE) {
		tabData->m_tabsLeftLimit = winWidth - tabData->m_paneBorder - tabData->m_tabWidth;
		tabData->m_tabsRightLimit = winWidth - tabData->m_paneBorder;
		tabData->m_tabsTopLimit = tabData->m_paneBorder + vertOffset;
		tabData->m_tabsBottomLimit = tabData->m_paneBorder + vertOffset + (tabData->m_tabHeight * tabData->m_tabCount);
	} else if (tabData->m_tabEdge == TP_LEFT_SIDE) {
		tabData->m_tabsLeftLimit = tabData->m_paneBorder;
		tabData->m_tabsRightLimit = tabData->m_paneBorder + tabData->m_tabWidth;
		tabData->m_tabsTopLimit = tabData->m_paneBorder + vertOffset;
		tabData->m_tabsBottomLimit = tabData->m_paneBorder + vertOffset + (tabData->m_tabHeight * tabData->m_tabCount);
	}
}

// FUNCTION: BFME2 0x003271D9 size=174 name=?GadgetTabControlComputeSubPaneSize@@YAXPAVGameWindow@@PAH111@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetTabControlComputeSubPaneSize(GameWindow *tabControl, int *width, int *height, int *x, int *y)
{
	int winWidth, winHeight;
	tabControl->winGetSize(&winWidth, &winHeight);

	TabControlData *tabData = getTabControlData(tabControl);

	if (tabData->m_tabEdge == TP_TOP_SIDE || tabData->m_tabEdge == TP_BOTTOM_SIDE)
		*height = winHeight - (2 * tabData->m_paneBorder) - tabData->m_tabHeight;
	else
		*height = winHeight - (2 * tabData->m_paneBorder);

	if (tabData->m_tabEdge == TP_LEFT_SIDE || tabData->m_tabEdge == TP_RIGHT_SIDE)
		*width = winWidth - (2 * tabData->m_paneBorder) - tabData->m_tabWidth;
	else
		*width = winWidth - (2 * tabData->m_paneBorder);

	if (tabData->m_tabEdge == TP_LEFT_SIDE)
		*x = tabData->m_paneBorder + tabData->m_tabWidth;
	else
		*x = tabData->m_paneBorder;

	if (tabData->m_tabEdge == TP_TOP_SIDE)
		*y = tabData->m_paneBorder + tabData->m_tabHeight;
	else
		*y = tabData->m_paneBorder;
}

