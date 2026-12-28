// The Apt online sign-in panel. The shell allocates 0xE0 bytes and
// the native constructor builds the shared screen base and account preferences.
#pragma once

#include "Common/GameSpyLoginPreferences.h"
#include "GameClient/AptOnlineScreen.h"

#include "GameClient/AptOnline.h"

class AptOnline::Login : public AptOnlineScreen
{
public:
	void OfficialSite(const char *);
	void GameSpy(const char *);
	void ServiceTerms(const char *);
	void CancelLogin(const char *);
	void AcceptLocale(const char *);
};

// The panel itself. The ledger has some of its Apt callbacks under AptOnline::Login and some under this class;
// deriving one from the other is only this header's way to express that.
class AptOnlineLogin : public AptOnline::Login
{
public:
	explicit AptOnlineLogin(AptOnline *screen);
	virtual ~AptOnlineLogin();

	virtual void InitGadgets() {}
	virtual void Update();
	virtual int rva005A6582(int window, int message, unsigned char key, int flags);
	virtual int GameWindowSystem(GameWindow *window, unsigned int message, unsigned int data1, unsigned int data2);
	virtual void slot6();
	virtual bool slot7() { return false; }

	void InitGadgets(const char *name, void *data, GameWindow *window);
	void CheckLogin();
	void OnAccountDeleted(bool success);
	void StartRequest(bool deleteNickname);
	void DeleteNickname();
	UnicodeString rva0056EB15();	// 0x0056EB15: the e-mail address
	bool rva0056F495(const UnicodeString &nickname);	// 0x0056F495: sets the nickname box unless it has that text

private:
	friend class AptOnline::Login;	// AcceptLocale reads the country list and stores the locale

	UnicodeString GetNickname();
	bool SetEmail(const UnicodeString &email);
	UnicodeString GetPassword();
	bool SetPassword(const UnicodeString &password, bool remember);
	bool IsRegistered();
	bool UpdateButtons();
	void rva0056DCBF(bool enable);	// 0x0056DCBF
	void RestoreLastLogin();

	GameSpyLoginPreferences m_preferences;
	GameWindow *m_emailCombo;
	GameWindow *m_nicknameCombo;
	GameWindow *m_passwordEntry;
	GameWindow *m_rememberInfo;
	unsigned int m_unk0xB4;
	GameWindow *m_countryList;
	int m_state;
	unsigned int m_boundGadgets;
	bool m_unk0xC4;
	bool m_unk0xC5;
	int m_unk0xC8;
	bool m_unk0xCC;
	bool m_unk0xCD;
	bool m_unk0xCE;
	bool m_unk0xCF;
	bool m_unk0xD0;	// passed to StartRequest
	bool m_unk0xD1;
	bool m_unk0xD2;
	int m_unk0xD4;	// the locale
	AsciiString m_unk0xD8;
	bool m_unk0xDC;
};

typedef char AptOnlineLoginSizeCheck[sizeof(AptOnlineLogin) == 0xE0 ? 1 : -1];

extern bool g_Va00E062F0;	// set when a locale is accepted without a selection
