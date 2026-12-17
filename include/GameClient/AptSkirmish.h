// AptSkirmish.h: the skirmish setup screen ("Skirmish.apt").
//
// Target facts (retail game.dat, RVAs; table addresses are VAs):
//  - Constructor 0x00522B0E (screen argument, game mode), destructor 0x00521977, deleting destructor 0x00521ABD; tables VA
//    0x00867910 (primary), 0x0086790C (AptCallbackHost secondary) and 0x008678B0 (the MpGameSetupOwner base, 23 slots).
//    SIZE 0x6DC (screen factory 0x002D21BB).
//  - Layout: _bfme_AptGameWindow (0x27C), MpGameSetupOwner (+0x27C), the embedded AptMpGameSetup at +0x288 (constructed with
//    mode 0x10000007, then rva004422B4(mode)), a 0x30-byte helper at +0x668 (constructor 0x005C19B6 from the callback host,
//    destructor 0x005C1A36), SkirmishPreferences at +0x698 (0x20 bytes), the state word at +0x6B8, +0x6BC an int, +0x6C0 a byte
//    (1 at construction), +0x6C1 and +0x6C2 bytes, +0x6C4 an int, a window link at +0x6C8 (constructor 0x00521623 with 10,
//    destructor 0x003148E6) and a UnicodeString at +0x6D8.
//  - The state word (+0x6B8): OnInitialized sets 1, OnAddProfileMenu-style callbacks 3 and 4, OnStatsMenu 8, OnExitStatsScreen
//    moves 8 and 9 back to 7, StartGame 10, and OnClosed starts the game (StartGameAfterCDCheck) when it is 11.
//  - The instance pointer is the map's g_00E04930 (an int-typed global) and the screen answers the MpGameSetupOwner slots with
//    AptSkirmish members the map spells QAE or UAE.
#pragma once
#ifndef BFME2_APTSKIRMISH_H
#define BFME2_APTSKIRMISH_H

#include "GameClient/BfmeAptGameWindow.h"
#include "GameClient/MpGameSetupOwner.h"
#include "GameClient/AptMpGameSetup.h"
#include "Common/SkirmishPreferences.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptSkirmishStats.h"
#include "GameClient/AptWindowLink.h"

class GameInfo;
class GameWindow;

class AptSkirmish : public _bfme_AptGameWindow, public MpGameSetupOwner
{
public:
	AptSkirmish(void *, int);						// 0x00522B0E
	virtual ~AptSkirmish();
	virtual WindowMsgHandledType input(unsigned int message, unsigned int key, unsigned int state);

	virtual void MpOwnerGetLocalPlayerName(UnicodeString &);	// Slot 14
	virtual bool MPOwnerValidatGameInfo(GameInfo *);
	virtual int OnUpdateData();
	// The MpGameSetupOwner overrides this screen's table at VA 0x008678B0 holds directly (the bodies never touch `this`).
	virtual bool MpOwnerSelectColor(GameSlot *, int);			// 0x005216CB: slot 4
	virtual bool MpOwnerSelectMap(const AsciiString &);			// 0x00521C5A: slot 7
	virtual bool MpOwnerSelectPlayer(GameSlot *, SlotState, const UnicodeString &);	// 0x00521B16: slot 9
	virtual bool MpOwnerSelectHandicap(GameSlot *, int);			// 0x005216FD: slot 5
	virtual bool MpOwnerSelectPlayerTemplate(GameSlot *, int);	// 0x005216DB: slot 10
	virtual bool MpOwnerSelectStartPosition(GameSlot *, int);	// 0x0052170D: slot 11
	virtual bool MpOwnerSelectTeam(GameSlot *, int);			// 0x005216ED: slot 12
	virtual void MpOwnerPrintMessage(const UnicodeString &, int);	// 0x00521AC8: slot 17 (the map spells it showError)
	virtual void slot18(bool, int);								// 0x00521B48: slot 18 (the setup panel starts the game: gives the heroes their create-a-hero data)
	virtual int rva005231B0(int, unsigned int, unsigned int);
	virtual void rva00523303();

	bool InitSetupPanel();							// 0x005216A6: gives the embedded setup panel the skirmish game
	void OnInitialized(const char *);
	void rva0052174E(const char *);
	void StartGame(const char *);
	void OnStatsMenu(const char *);
	void OnProfilePopupCancel(const char *);
	void OnExitStatsScreen(const char *);
	void rva00521841();
	void InitCreateAHeroOnStartGame();
	void OnAddProfileAccept(const char *);
	void StartGameAfterCDCheck();
	void OnClosed(const char *);
	void OnNewProfileMenu(const char *);
	void rva00522556();
	void OnDeleteProfileMenu(const char *);
	void OnChangeProfileMenu(const char *);
	void OnDeleteProfile(const char *);
	void OnChangeProfile(const char *);
	void rva00522A91();
	UnicodeString GetListboxProfileSelectedName();
	void ReleaseGadgets();							// 0x00521658: saves the settings and drops the screen's gadgets
	void InitGadgets(const char *, void *, GameWindow *);	// Binds the profile name entry and the profile list
	bool InitTheGame();
	static void OpenScreen(int mode);				// Pushes "Skirmish.apt" unless the screen is open

	AptMpGameSetup m_setup;							// +0x288
	Rva005C1A36 m_stats;							// +0x668
	SkirmishPreferences m_preferences;				// +0x698
	int m_state;									// +0x6B8
	int m_x6BC;										// +0x6BC
	bool m_flag6C0;									// +0x6C0 (1 at construction)
	bool m_flag6C1;									// +0x6C1
	bool m_flag6C2;									// +0x6C2
	unsigned char m_pad6C3;
	GameWindow *m_profileList;						// +0x6C4: the "Skirmish::SelectProfile" list box (rva00522556 refills it)
	AptWindowLink m_profileNameEntry;				// +0x6C8: the link to the profile name text entry (its target at +0x6D0; OnNewProfileMenu 0x00521E76 focuses it and clears its text)
	int m_profileNameMaxChars;						// +0x6D4: the link's own word (10 at construction)
	UnicodeString m_text;							// +0x6D8
};
typedef char AptSkirmishSizeCheck[sizeof(AptSkirmish)==0x6DC ? 1 : -1];

#endif
