// SoundSelectorInterface.h: the interface the sound-selector client behaviors (Random, Upgrade and
// ModelCondition) add as their second base. Its own table holds three __purecall slots.
#pragma once
#ifndef BFME2_SOUND_SELECTOR_INTERFACE_H
#define BFME2_SOUND_SELECTOR_INTERFACE_H

#include "Common/GameType.h"

class AsciiString;
struct SoundSelection;

class SoundSelectorInterface
{
public:
	virtual Bool selectByIndex(Int index, SoundSelection *selection) = 0;					// slot 0
	virtual Bool selectByName(const AsciiString &name, SoundSelection *selection) = 0;		// slot 1
	virtual Bool getSelectedValue(UnsignedInt *value) = 0;									// slot 2
};

#endif
