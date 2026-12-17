// AptCampaignMenu.h: the in-game campaign menu ("CampaignMenu.apt").
//
// Target facts (retail game.dat, RVAs; table addresses are VAs):
//  - Constructor 0x005212FC (one argument for _bfme_AptGameWindow's constructor 0x0051268C), destructor 0x00521206, deleting destructor
//    0x005212E0; tables VA 0x00867720 (primary) and 0x0086771C (AptCallbackHost secondary). SIZE 0x288 (screen factory 0x002D2181).
//  - Members: +0x27C and +0x280 ints and +0x284 a byte (the constructor zeroes all three through one pointer to +0x27C). The byte
//    is the "victorious" flag Victorious 0x0052112F answers. The menu instance is the map's g_Va00E0492C.
//  - The buttons: OnBttnSaveGame and OnBttnLoadGame open AptSaveLoad (kind 3 and 2, mode 1).
#pragma once
#ifndef BFME2_APTCAMPAIGNMENU_H
#define BFME2_APTCAMPAIGNMENU_H

#include "GameClient/BfmeAptGameWindow.h"

struct AptCampaignMenuNames
{
	AsciiString m_first;
	AsciiString m_second;
};

class AptCampaignMenu : public _bfme_AptGameWindow
{
public:
	AptCampaignMenu(void *);						// 0x005212FC
	virtual ~AptCampaignMenu();
	virtual WindowMsgHandledType input(unsigned int message, unsigned int key, unsigned int state);	// Keeps the Escape key

	void Victorious(int, char *, bool);
	void rva0052115F(const char *);					// (focuses the menu window; no map name)
	void OnBttnMainMenu(const char *);				// Closes the menu and keeps the shell background
	void OnBttnLastMission(const char *);			// Restarts the current linear campaign mission
	void OnBttnNextMission(const char *);			// Reports the current mission complete
	void OnBttnSaveGame(const char *);
	void OnBttnLoadGame(const char *);

	AptCampaignMenuNames m_names;					// +0x27C
	bool m_victorious;								// +0x284
	unsigned char m_pad285[3];
};
extern AptCampaignMenu *TheAptCampaignMenu;			// VA 0x00E0492C
typedef char AptCampaignMenuSizeCheck[sizeof(AptCampaignMenu)==0x288 ? 1 : -1];

#endif
