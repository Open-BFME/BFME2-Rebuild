// LivingWorldMessage.h: a pop-up message of the War of the Ring map. LivingWorldLogic queues the messages as
// reference-counted handles (AptRef) and shows one at a time.
#pragma once
#ifndef BFME2_LIVINGWORLDMESSAGE_H
#define BFME2_LIVINGWORLDMESSAGE_H

#include "Apt/AptRef.h"
#include "Common/GameType.h"

class LivingWorldMessage : public AptRefTarget
{
public:
	unsigned char m_unk0x08[0x25 - 0x08];
	Bool m_modal;			// +0x25, holds the turn phase while the message is shown
};

#endif
