// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0032739B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GadgetTabControl.h"
#include "GameClient/GameWindowCreationData.h"
#include "GameClient/GameWindowManager.h"
#include "GameClient/WinInstanceData.h"
#include <stdio.h>
#include <algorithm>
using std::min;
// FUNCTION: BFME2 0x0032739B size=96 name=?GadgetTabControlShowSubPane@@YAXPAVGameWindow@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetTabControlShowSubPane(GameWindow *tabControl, int whichPane)
{
	TabControlData *tabData = getTabControlData(tabControl);
	for (int paneIndex = 0; paneIndex < 8; paneIndex++) {
		if (tabData->m_subPanes[paneIndex])
			tabData->m_subPanes[paneIndex]->winHide(true);
	}
	if (tabData->m_subPanes[whichPane])
		tabData->m_activeTab = whichPane;
	else
		tabData->m_activeTab = 0;
	tabData->m_activeTab = min(tabData->m_tabCount - 1, tabData->m_activeTab);
	tabData->m_subPanes[tabData->m_activeTab]->winHide(false);
}
// FUNCTION: BFME2 0x003273FB size=149 name=?GadgetTabControlInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetTabControlInput(GameWindow *tabControl, unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	TabControlData *tabData = getTabControlData(tabControl);
	int tabX, tabY;
	tabControl->winGetScreenPosition(&tabX, &tabY);
	int mouseX = (int)(mData1 & 0xFFFF) - tabX;
	int mouseY = (int)(mData1 >> 16) - tabY;
	int tabsLeft = tabData->m_tabsLeftLimit;
	int tabsRight = tabData->m_tabsRightLimit;
	int tabsBottom = tabData->m_tabsBottomLimit;
	int tabsTop = tabData->m_tabsTopLimit;
	switch (msg) {
	case GWM_LEFT_DOWN: {
		if (mouseX < tabsLeft || mouseX > tabsRight || mouseY < tabsTop || mouseY > tabsBottom)
			return MSG_HANDLED;
		int distanceIn;
		int tabSize;
		if (tabData->m_tabEdge == 4 || tabData->m_tabEdge == 5) {
			distanceIn = mouseY - tabsTop;
			tabSize = tabData->m_tabHeight;
		} else {
			distanceIn = mouseX - tabsLeft;
			tabSize = tabData->m_tabWidth;
		}
		int tabPressed = distanceIn / tabSize;
		if (!tabData->m_subPaneDisabled[tabPressed] && tabPressed != tabData->m_activeTab)
			GadgetTabControlShowSubPane(tabControl, tabPressed);
	}
	default:
		return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
// FUNCTION: BFME2 0x00327490 size=250 name=?GadgetTabControlCreateSubPanes@@YAXPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetTabControlCreateSubPanes(GameWindow *tabControl)
{
	TabControlData *tabData = getTabControlData(tabControl);
	int width, height, x, y;
	GadgetTabControlComputeSubPaneSize(tabControl, &width, &height, &x, &y);

	for (int paneIndex = 0; paneIndex < 8; paneIndex++) {
		if (tabData->m_subPanes[paneIndex] == 0) {
			GameWindowCreationData createData;
			createData.parent = tabControl;
			createData.status = 0;
			createData.x = x;
			createData.y = y;
			createData.system = PassSelectedButtonsToParentSystem;
			tabData->m_subPanes[paneIndex] = TheWindowManager->winCreate(&createData);
			WinInstanceData *instData = tabData->m_subPanes[paneIndex]->winGetInstanceData();
			instData->m_style |= 0x4000;
			char buffer[20];
			sprintf(buffer, "Pane %d", paneIndex);
			instData->m_decoratedNameString = buffer;
			tabData->m_subPanes[paneIndex]->winEnable((tabControl->winGetStatus() >> 3) & 1);
		} else {
			tabData->m_subPanes[paneIndex]->winSetSize(width, height);
			tabData->m_subPanes[paneIndex]->winSetPosition(x, y);
		}
	}

	GadgetTabControlShowSubPane(tabControl, tabData->m_activeTab);
}
