// GameSpy Presence SDK
// Copyright 1999-2001 GameSpy Industries, Inc. See NOTICE.
// ANSI declarations from the vendored SDK for engine translation units.

#ifndef BFME2_GAMESPY_PRESENCE_H
#define BFME2_GAMESPY_PRESENCE_H

#include <windows.h>

enum GPEnum
{
	GP_ERROR = 0,
	GP_RECV_BUDDY_REQUEST,
	GP_RECV_BUDDY_STATUS,
	GP_RECV_BUDDY_MESSAGE,
	GP_RECV_GAME_INVITE,
	GP_BLOCKING = 1,
	GP_CHECK_CACHE = 1,
	GP_FATAL = 1
};
typedef enum _GPResult
{
	GP_NO_ERROR,
	GP_MEMORY_ERROR,
	GP_PARAMETER_ERROR,
	GP_NETWORK_ERROR,
	GP_SERVER_ERROR
} GPResult;

typedef enum _GPErrorCode
{
	// General.
	///////////
	GP_GENERAL = 0x0000,
	GP_PARSE,
	GP_NOT_LOGGED_IN,
	GP_BAD_SESSKEY,
	GP_DATABASE,
	GP_NETWORK,
	GP_FORCED_DISCONNECT,
	GP_CONNECTION_CLOSED,

	// Login.
	/////////
	GP_LOGIN = 0x0100,
	GP_LOGIN_TIMEOUT,
	GP_LOGIN_BAD_NICK,
	GP_LOGIN_BAD_EMAIL,
	GP_LOGIN_BAD_PASSWORD,
	GP_LOGIN_BAD_PROFILE,
	GP_LOGIN_PROFILE_DELETED,
	GP_LOGIN_CONNECTION_FAILED,
	GP_LOGIN_SERVER_AUTH_FAILED,
	GP_LOGIN_BAD_UNIQUENICK,
	GP_LOGIN_BAD_PREAUTH,

	// Newuser.
	///////////
	GP_NEWUSER = 0x0200,
	GP_NEWUSER_BAD_NICK,
	GP_NEWUSER_BAD_PASSWORD,
	GP_NEWUSER_UNIQUENICK_INVALID,
	GP_NEWUSER_UNIQUENICK_INUSE,

	// Updateui.
	////////////
	GP_UPDATEUI = 0x0300,
	GP_UPDATEUI_BAD_EMAIL,

	// Newprofile.
	//////////////
	GP_NEWPROFILE = 0x0400,
	GP_NEWPROFILE_BAD_NICK,
	GP_NEWPROFILE_BAD_OLD_NICK,

	// Updatepro.
	/////////////
	GP_UPDATEPRO = 0x0500,
	GP_UPDATEPRO_BAD_NICK,

	// Addbuddy.
	////////////
	GP_ADDBUDDY = 0x0600,
	GP_ADDBUDDY_BAD_FROM,
	GP_ADDBUDDY_BAD_NEW,
	GP_ADDBUDDY_ALREADY_BUDDY,

	// Authadd.
	///////////
	GP_AUTHADD = 0x0700,
	GP_AUTHADD_BAD_FROM,
	GP_AUTHADD_BAD_SIG,

	// Status.
	//////////
	GP_STATUS = 0x0800,

	// Bm.
	//////
	GP_BM = 0x0900,
	GP_BM_NOT_BUDDY,

	// Getprofile.
	//////////////
	GP_GETPROFILE = 0x0A00,
	GP_GETPROFILE_BAD_PROFILE,

	// Delbuddy.
	////////////
	GP_DELBUDDY = 0x0B00,
	GP_DELBUDDY_NOT_BUDDY,

	// Delprofile.
	/////////////
	GP_DELPROFILE = 0x0C00,
	GP_DELPROFILE_LAST_PROFILE,

	// Search.
	//////////
	GP_SEARCH = 0x0D00,
	GP_SEARCH_CONNECTION_FAILED,

	// Check.
	/////////
	GP_CHECK = 0x0E00,
	GP_CHECK_BAD_EMAIL,
	GP_CHECK_BAD_NICK,
	GP_CHECK_BAD_PASSWORD,

	// Revoke.
	//////////
	GP_REVOKE = 0x0F00,
	GP_REVOKE_NOT_BUDDY,

	// Registeruniquenick.
	//////////////////////
	GP_REGISTERUNIQUENICK = 0x1000,
	GP_REGISTERUNIQUENICK_TAKEN,
	GP_REGISTERUNIQUENICK_RESERVED,
	GP_REGISTERUNIQUENICK_BAD_NAMESPACE
} GPErrorCode;

#define GP_NICK_LEN                 31
#define GP_UNIQUENICK_LEN           51
#define GP_FIRSTNAME_LEN            31
#define GP_LASTNAME_LEN             31
#define GP_EMAIL_LEN                51
#define GP_HOMEPAGE_LEN             76
#define GP_ZIPCODE_LEN              11
#define GP_COUNTRYCODE_LEN          3
#define GP_PLACE_LEN                128
#define GP_AIMNAME_LEN              51
#define GP_REASON_LEN               1025
#define GP_STATUS_STRING_LEN        256
#define GP_LOCATION_STRING_LEN      256

// The engine passes the SDK's opaque connection handle by address.
class GPConnection;
typedef int GPProfile;

struct GPErrorArg
{
	GPResult result;
	GPErrorCode errorCode;
	char * errorString;
	GPEnum fatal;
};

struct GPConnectResponseArg
{
	GPResult result;
	GPProfile profile;
	char uniquenick[GP_UNIQUENICK_LEN];
};

struct GPGetInfoResponseArg
{
	GPResult result;
	GPProfile profile;
	char nick[GP_NICK_LEN];
	char uniquenick[GP_UNIQUENICK_LEN];
	char email[GP_EMAIL_LEN];
	char firstname[GP_FIRSTNAME_LEN];
	char lastname[GP_LASTNAME_LEN];
	char homepage[GP_HOMEPAGE_LEN];
	int icquin;
	char zipcode[GP_ZIPCODE_LEN];
	char countrycode[GP_COUNTRYCODE_LEN];
	float longitude; // negative is west, positive is east.  (0, 0) means unknown.
	float latitude;  // negative is south, positive is north.  (0, 0) means unknown.
	char place[GP_PLACE_LEN];  // e.g., "USA|California|Irvine", "South Korea|Seoul", "Turkey"
	int birthday;
	int birthmonth;
	int birthyear;
	GPEnum sex;
	GPEnum publicmask;
	char aimname[GP_AIMNAME_LEN];
	int pic;
	int occupationid;
	int industryid;
	int incomeid;
	int marriedid;
	int childcount;
	int interests1;
	int ownership1;
	int conntypeid;
};

struct GPRecvBuddyRequestArg
{
	GPProfile profile;
	unsigned int date;
	char reason[GP_REASON_LEN];
};

struct GPBuddyStatus
{
	GPProfile profile;
	GPEnum status;
	char statusString[GP_STATUS_STRING_LEN];
	char locationString[GP_LOCATION_STRING_LEN];
	unsigned int ip;
	int port;
};

struct GPRecvBuddyStatusArg
{
	GPProfile profile;
	unsigned int date;
	int index;
};

struct GPRecvBuddyMessageArg
{
	GPProfile profile;
	unsigned int date;
	char * message;
};

struct GPRecvGameInviteArg
{
	GPProfile profile;
	int productID;
	char location[GP_LOCATION_STRING_LEN];
};

extern "C"
{
	typedef void (*GPGetInfoCallback)(GPConnection *connection, GPGetInfoResponseArg *arg, LPVOID context);
	GPResult gpGetInfo(GPConnection *connection, GPProfile profile, GPEnum checkCache,
		GPEnum blocking, GPGetInfoCallback callback, LPVOID param);
	GPResult gpGetBuddyStatus(GPConnection *connection, int index, GPBuddyStatus *status);
}

#endif
