// cl: /O1
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// psdk
#include <winsock2.h>
#include "GameNetwork/GameInfo.h"
#include "GameNetwork/LANGameInfo.h"
#include "GameNetwork/LANAPI.h"
#include "GameClient/Image.h"
#include <string.h>

// FUNCTION: BFME2 0x00447794 size=51 name=?getLocalSlotNum@LANGameInfo@@UBEHXZ evidence=N:ledger tier=B hypothesis:cohesion
const LANGameSlot *LANGameInfo::getLANSlot(Int slotNum) const
{
	if (slotNum < 0 || slotNum >= MAX_SLOTS)
		return 0;
	return &m_LANSlot[slotNum];
}

Int LANGameInfo::getLocalSlotNum() const
{
	Int localSlot = -1;
	if (m_inGame)
	{
		for (Int i = 0; i < MAX_SLOTS; ++i)
		{
			const LANGameSlot *slot = getLANSlot(i);
			if (slot->isLocalPlayer())
			{
				localSlot = i;
				break;
			}
		}
	}
	return localSlot;
}

// FUNCTION: BFME2 0x004477C7 size=20 name=?amIHost@LANGameInfo@@QBE_NXZ evidence=N:ledger tier=B hypothesis:cohesion
Bool LANGameInfo::amIHost()
{
	if (!m_inGame)
		return false;
	return m_LANSlot[0].isLocalPlayer();
}

// FUNCTION: BFME2 0x004477E0 size=47 name=?resetAccepted@LANGameInfo@@UAEXXZ evidence=N:ledger tier=B hypothesis:cohesion
void LANGameInfo::resetAccepted()
{
	if (TheLAN)
		TheLAN->ResetGameStartTimer();

	for (Int i = 0; i < MAX_SLOTS; ++i)
		m_LANSlot[i].unAccept();
}

// FUNCTION: BFME2 0x0044780F size=54 name=?NetworkBufferAppendRaw@@YAPADPADPAXI0@Z evidence=N:ledger tier=B hypothesis:cohesion

char *NetworkBufferAppendRaw(char *buffer, void *data, unsigned int size, char *end)
{
	if (end && (buffer > end || buffer + size > end))
		return buffer;
	memcpy(buffer, data, size);
	return buffer + size;
}

// FUNCTION: BFME2 0x00447845 size=38 name=?Rva00447845WriteU16@@YAPADPADG0@Z evidence=?:placeholder tier=B hypothesis:cohesion
char *Rva00447845WriteU16(char *buffer, unsigned short value, char *end)
{
	unsigned short networkValue = htons(value);
	return NetworkBufferAppendRaw(buffer, &networkValue, sizeof(networkValue), end);
}

// FUNCTION: BFME2 0x0044786B size=38 name=?Rva0044786BWriteU32@@YAPADPADI0@Z evidence=?:placeholder tier=B hypothesis:cohesion
char *Rva0044786BWriteU32(char *buffer, unsigned int value, char *end)
{
	unsigned int networkValue = htonl(value);
	return NetworkBufferAppendRaw(buffer, &networkValue, sizeof(networkValue), end);
}

// FUNCTION: BFME2 0x00447891 size=24 name=?Rva00447891Write1@@YAPADPADD0@Z evidence=?:placeholder tier=B hypothesis:cohesion
char *Rva00447891Write1(char *buffer, char value, char *end)
{
	return NetworkBufferAppendRaw(buffer, &value, sizeof(value), end);
}

// FUNCTION: BFME2 0x004478A9 size=96 name=?NetworkBufferAppend@@YAPADPADPBD0@Z evidence=N:ledger tier=B hypothesis:cohesion
char *NetworkBufferAppend(char *buffer, const char *string, char *end)
{
	if (end != 0)
	{
		if (buffer >= end)
			return buffer;
		int room = end - buffer;
		if (room < 1)
			return buffer;
		strncpy(buffer, string, room);
		if (buffer + strlen(string) >= end)
		{
			end[-1] = 0;
			return end;
		}
	}
	else
	{
		strcpy(buffer, string);
	}
	return buffer + strlen(string) + 1;
}

// FUNCTION: BFME2 0x00447909 size=54 name=?NetworkBufferReadRaw@@YAPADPADPAXI0@Z evidence=N:ledger tier=B hypothesis:cohesion

char *NetworkBufferReadRaw(char *buffer, void *data, unsigned int size, char *end)
{
	if (end && (buffer > end || buffer + size > end))
		return buffer;
	memcpy(data, buffer, size);
	return buffer + size;
}

// FUNCTION: BFME2 0x0044793F size=45 name=?Rva0044793FReadU32@@YAPADPADPAI0@Z evidence=?:placeholder tier=B hypothesis:cohesion
char *Rva0044793FReadU32(char *buffer, UnsignedInt *value, char *end)
{
	char *next = NetworkBufferReadRaw(buffer, &buffer, 4, end);
	*value = ntohl((UnsignedInt)buffer);
	return next;
}

// FUNCTION: BFME2 0x0044796C size=46 name=?Rva0044796CReadU16@@YAPADPADPAG0@Z evidence=?:placeholder tier=B hypothesis:cohesion
char *Rva0044796CReadU16(char *buffer, UnsignedShort *value, char *end)
{
	char *next = NetworkBufferReadRaw(buffer, &buffer, 2, end);
	*value = ntohs((UnsignedInt)buffer);
	return next;
}

// FUNCTION: BFME2 0x0044799A size=23 name=?Rva0044799ACopy1@@YAPADPADPAX0@Z evidence=?:placeholder tier=B hypothesis:cohesion
char *Rva0044799ACopy1(char *buffer, void *value, char *end)
{
	return NetworkBufferReadRaw(buffer, value, 1, end);
}

// FUNCTION: BFME2 0x004479B1 size=76 name=?rva004479B1@GameSlot@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:cohesion
LANPlayer *LANGameSlot::getUser()
{
	if (isHuman())
	{
		m_user.m_address = m_address;
		m_user.m_lastHeard = m_lastHeard;
		m_user.m_name = m_name;
		m_user.m_next = 0;
		return &m_user;
	}
	return 0;
}


// FUNCTION: BFME2 0x004479FD size=69 name=?rva004479FD@Rva004479FD@@QAEAAU1@ABU1@@Z evidence=?:placeholder tier=B hypothesis:cohesion
LANPlayer &LANPlayer::operator=(const LANPlayer &that)
{
	m_name = that.m_name;
	m_login = that.m_login;
	m_host = that.m_host;
	m_lastHeard = that.m_lastHeard;
	m_next = that.m_next;
	m_address = that.m_address;
	return *this;
}


// FUNCTION: BFME2 0x00447A5C size=55 name=?rva00447A5C@Rva00447A5C@@QAEXVUnicodeString@@@Z evidence=?:placeholder tier=B hypothesis:cohesion
void LANGameSlot::setUserLogin(UnicodeString login)
{
	m_user.m_login = login;
}


// FUNCTION: BFME2 0x00447A93 size=55 name=?rva00447A93@Rva00447A93@@QAEXVUnicodeString@@@Z evidence=?:placeholder tier=B hypothesis:cohesion
void LANGameSlot::setUserHost(UnicodeString host)
{
	m_user.m_host = host;
}


// The destructor of LANPlayer (0x00447ACA) and the implicit destructor of LANGameSlot (0x00447B0E, with its deleting copy 0x0044818B)
// are emitted here with the constructor below; they carry no FUNCTION row of their own (COMDAT rows of this object).
LANPlayer::~LANPlayer()
{
}

// FUNCTION: BFME2 0x00447B58 size=69 name=?rva00447B58@Rva00447B0E@@QAEAAU1@ABU1@@Z evidence=?:placeholder tier=B hypothesis:cohesion
LANGameSlot &LANGameSlot::operator=(const LANGameSlot &that)
{
	GameSlot::operator=(that);
	m_user = that.m_user;
	m_serial = that.m_serial;
	m_lastHeard = that.m_lastHeard;
	return *this;
}


// FUNCTION: BFME2 0x00447B9D size=67 name=?setMapForwarder@GameInfo@@QAEXVAsciiString@@@Z evidence=N:ledger tier=B hypothesis:cohesion
void GameInfo::setMapForwarder(AsciiString mapName)
{
	setMap(mapName);
}

// FUNCTION: BFME2 0x00447BE0 size=102 name=?rva00401015@LANGameInfo@@UAEPBVImage@@H@Z evidence=?:placeholder tier=B hypothesis:cohesion
const Image *LANGameInfo::rva00401015(Int column)
{
	switch (column)
	{
		case 2:
			if (isGameInProgress())
				return TheMappedImageCollection->findImageByName(AsciiString("AptLock"));
			return 0;
	}
	return GameInfo::rva00401015(column);
}

// FUNCTION: BFME2 0x00447C46 size=99 name=?GenerateGameOptionsString@@YA?AVAsciiString@@XZ evidence=N:ledger tier=B hypothesis:cohesion
AsciiString GenerateGameOptionsString()
{
	if (TheLAN->GetMyGame() == 0 || !TheLAN->GetMyGame()->LANGameInfo::amIHost())
		return AsciiString::TheEmptyString;

	return GameInfoToAsciiString(TheLAN->GetMyGame(), true);
}

// FUNCTION: BFME2 0x00447CA9 size=812 name=?GameInfoToByteBuffer@@YAXPAVLANGameInfo@@PADH@Z evidence=N:ledger tier=B hypothesis:cohesion

char *NetworkBufferRead(char *buffer, StringBase<char> *str, char *end)
{
	str->set("");
	if (end && (buffer >= end || end - buffer < 1))
		return buffer;
	while (*buffer != 0)
	{
		if (end && buffer >= end)
			return end;
		str->concat(*buffer);
		++buffer;
	}
	return buffer + 1;
}

// FUNCTION: BFME2 0x0044802D size=92 name=?Rva0044802D@@YAXPADH@Z evidence=?:placeholder tier=A
void Rva0044802D(char *buffer, Int size)
{
	if (TheLAN->GetMyGame() != 0 && TheLAN->GetMyGame()->LANGameInfo::amIHost())
		GameInfoToByteBuffer(TheLAN->GetMyGame(), buffer, size);
	else
		memset(buffer, 0, size);
}

LANGameSlot::LANGameSlot()
{
	m_lastHeard = 0;
}

// FUNCTION: BFME2 0x004481A7 size=45 name=?isPlayer@Rva004481A7@@QBE_NVUnicodeString@@@Z evidence=?:placeholder tier=A
Bool LANGameSlot::isPlayer(UnicodeString userName) const
{
	return m_state == SLOT_PLAYER && userName.compareNoCase(m_name) == 0;
}


// FUNCTION: BFME2 0x004481D4 size=162 name=??0LANGameInfo@@QAE@XZ evidence=N:ledger tier=A
LANGameInfo::LANGameInfo()
	: m_next(0), m_lastHeard(0)
{
	m_isDirectConnect = false;
	for (UnsignedInt i = 0; i < MAX_SLOTS; ++i)
		setSlotPointer(i, &m_LANSlot[i]);
	m_localAddress = *TheLAN->GetLocalAddress();
}


// FUNCTION: BFME2 0x00448276 size=6 name=?name@Rva00448276Named@@QBEPBDXZ evidence=?:placeholder tier=A
const char *LANGameInfo::GetSnapshotName() const
{
	return "LANGameInfo";
}


// FUNCTION: BFME2 0x00448280 size=30 name=?rva00448280@Rva00448280@@QAE?AVUnicodeString@@XZ evidence=?:placeholder tier=B hypothesis:cohesion
UnicodeString LANGameInfo::getName()
{
	return m_name;
}

// FUNCTION: BFME2 0x0044829E size=25 name=?rva0044829E@Rva004482B7@@QAE?AVUnicodeString@@XZ evidence=?:placeholder tier=B hypothesis:cohesion
UnicodeString LANGameInfo::getGameName() const
{
	return getPlayerName(0);
}

