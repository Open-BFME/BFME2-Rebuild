// RandomSoundSelectorClientBehavior.h: a client behavior that rolls a random number and, while it is
// under the module data's Chance, offers the module data's voice priority. SIZE 0x18.
// Bases: ClientBehaviorModule (0xC), then SoundSelectorInterface at +0xC.
#pragma once
#ifndef BFME2_RANDOM_SOUND_SELECTOR_CLIENT_BEHAVIOR_H
#define BFME2_RANDOM_SOUND_SELECTOR_CLIENT_BEHAVIOR_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ClientBehaviorModule.h"
#include "GameLogic/Module/RandomSoundSelectorClientBehaviorModuleData.h"
#include "GameLogic/Module/SoundSelectorInterface.h"

class Thing;
class ModuleData;
class Xfer;

class RandomSoundSelectorClientBehavior : public ClientBehaviorModule, public SoundSelectorInterface
{
public:
	RandomSoundSelectorClientBehavior(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;

	virtual Bool selectByIndex(Int index, SoundSelection *selection);
	virtual Bool selectByName(const AsciiString &name, SoundSelection *selection);
	virtual Bool getSelectedValue(UnsignedInt *value);

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	const RandomSoundSelectorClientBehaviorModuleData *getRandomSoundSelectorClientBehaviorModuleData() const
	{
		return static_cast<const RandomSoundSelectorClientBehaviorModuleData *>(m_moduleData);
	}
	void reroll();

	Real m_roll;				// +0x10 the last roll, from 0 to 1
	UnsignedInt m_rollFrame;	// +0x14 the client frame of the last roll
};
// SIZE 0x18
typedef char RandomSoundSelectorClientBehavior_size[(sizeof(RandomSoundSelectorClientBehavior) == 0x18) ? 1 : -1];

#endif
