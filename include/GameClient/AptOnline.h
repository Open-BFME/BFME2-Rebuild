// AptOnline.h: the online shell screen's class (the ledger's name for the Apt callbacks "AptOnline::Options", "AptOnline::ShellExit" and
// so on). Only what the rows written so far use is declared; the screen's SIZE and the other members are not recovered yet.
//
// Target facts (retail game.dat): derives from _bfme_AptGameWindow (members from +0x27C). The sub-screens OnlineQuickMatch and
// OnlineHome carry the scope AptOnline:: in the ledger, so they are nested classes.
#pragma once
#ifndef BFME2_APTONLINE_H
#define BFME2_APTONLINE_H

#include <vector>
#include "GameClient/BfmeAptGameWindow.h"
#include "GameClient/AptOnlineScreen.h"
#include "Common/AsciiString.h"
#include "GameNetwork/GameSpy/BuddyDefs.h"

// The online shell screen. The ledger names the Apt callbacks "AptOnline::..." (Options, ShellExit, ShellLoadScreen, ShellUnloadScreen,
// ExternFunc) and LoadChildScreen "AptOnlineShell::..."; the members below are the screen's, so AptOnline holds them and
// AptOnlineShell derives it.
class AptOnline : public _bfme_AptGameWindow
{
public:
	class OnlineQuickMatch;							// the sub-screens the shell hosts
	class OnlineHome;
	class Stats;
	class Login;

	void Options(const char *);						// "AptOnline::Options" opens the options screen
	void ExternFunc(int query, char *value, bool set);	// The Apt variables "OnlineShellStartScreen" (0, read only) and "OnlineAdvMode" (1, the GameSpy misc preference InAdvMode)
	void ShellUnloadScreen(const char *name);		// "AptOnline::ShellUnloadScreen" deletes the child screen of that name
	void ShellExit(const char *);					// "AptOnline::ShellExit" forgets the two pending screen ids and re-enables the window manager
	void forgetBuddyInvite();						// Resets the pending buddy invite while the shell is open
	void closeBuddyInviteMessageBox();				// Closes the invite's message box when one is open, then resets the pending invite

	bool m_active;									// +0x27C (set by 0x00516EA7, cleared by 0x005174E4)
	unsigned char m_pad27D[3];
	_STL::vector<AptOnlineScreen *> m_children;		// +0x280 the sub-screens the shell hosts (begin +0x280, end +0x284)
	AsciiString m_pendingScreen;					// +0x28C the name of the sub-screen to load next (LoadChildScreen 0x00517027)
	AptOnlineScreen *m_current;						// +0x290 the current sub-screen (0x005174E4 releases it through its slot 2)
	AsciiString m_currentName;						// +0x294 the name of the current sub-screen (ExternFunc 0x00517207 answers it for "OnlineShellStartScreen")
	// +0x298 the pending buddy invite and the message box shown for it
	struct PendingInvite
	{
		BuddyInviteGameInfo m_info;						// +0x00
		int m_messageBox;							// +0x18 (0x005170CD closes the message box while it is set)

		void clear();								// 0x00516FA0
	};

	PendingInvite m_pendingInvite;					// +0x298
	int m_preferredGroupRoom;						// +0x2B4
	bool m_reloadPending;							// +0x2B8 (set by 0x005174E4, consumed by 0x005170F1)
};

#endif
