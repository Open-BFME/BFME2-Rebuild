// The GameSpy login profile. Native construction delegates to UserPreferences
// and adds the four account maps, followed by loading GameSpyLogin.ini.
#pragma once

#include <stdio.h>
#include <list>
#include "Common/UserPreferences.h"

class GameSpyLoginPreferences : public UserPreferences
{
public:
	GameSpyLoginPreferences();
	virtual ~GameSpyLoginPreferences();
	virtual bool write();
	virtual bool load(AsciiString filename);

	AsciiString getPasswordForEmail(AsciiString email);
	void addLogin(AsciiString email, AsciiString nick, AsciiString password, AsciiString date);	// 0x005CACDE
	void setLastEmail(const AsciiString &email);
	void deleteEmail(AsciiString email);
	void deleteNick(const AsciiString &email, const AsciiString &nickname);
	bool addClan(const AsciiString &email, const AsciiString &clan);
	void deleteClan(const AsciiString &email, const AsciiString &clan);
	const _STL::list<AsciiString> &rva005CA211(const AsciiString &email);

private:
	typedef _STL::map<AsciiString, _STL::list<AsciiString> > AccountListMap;

	void writeAccountList(AccountListMap &accounts, const char *prefix, FILE *fp);

	PreferenceMap m_passwordsByEmail;  // +0x14
	PreferenceMap m_unk0x20;
	AccountListMap m_nicknamesByEmail;  // +0x2C
	AccountListMap m_clansByEmail;      // +0x38
};

typedef char GameSpyLoginPreferencesSizeCheck[sizeof(GameSpyLoginPreferences) == 0x44 ? 1 : -1];
