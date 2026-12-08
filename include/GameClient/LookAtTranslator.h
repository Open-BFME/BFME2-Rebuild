// LookAtTranslator.h: the translator that scrolls and turns the tactical camera.
// Target facts: the constructor 0x0042E926 installs the three-slot table at RVA 0x0083C938. Slot 0 is
// translateGameMessage 0x0042E9EC, slot 1 the deleting destructor 0x0042E9D0 and slot 2 0x0042E8AB, which
// returns the address of a screen position while the right button scrolls and NULL otherwise (Zero Hour's
// getRMBScrollAnchor). The members are not modelled here.
#pragma once
#ifndef BFME2_LOOKATTRANSLATOR_H
#define BFME2_LOOKATTRANSLATOR_H

#include "Common/GameMessageTranslator.h"

struct ICoord2D;

class LookAtTranslator : public GameMessageTranslator
{
public:
	virtual GameMessageDisposition translateGameMessage(const GameMessage *message);	// slot 0
	virtual const ICoord2D *getRMBScrollAnchor();										// slot 2
};

extern LookAtTranslator *TheLookAtTranslator;

#endif
