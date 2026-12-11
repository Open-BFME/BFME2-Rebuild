#pragma once

#include "GameClient/AptMessenger.h"

class AptMessengerLan : public AptMessenger
{
public:
	virtual int OnUpdateData();

	bool m_showLobby;
};

typedef char AptMessengerLanSizeCheck[sizeof(AptMessengerLan) == 0x2A4 ? 1 : -1];
