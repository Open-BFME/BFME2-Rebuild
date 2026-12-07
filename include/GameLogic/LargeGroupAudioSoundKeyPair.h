// LargeGroupAudioSoundKeyPair: one Sound block of a LargeGroupAudioMap, owning the
// per-grid cell tables that duck neighbouring sounds.
#pragma once
#ifndef BFME2_LARGE_GROUP_AUDIO_SOUND_KEY_PAIR_H
#define BFME2_LARGE_GROUP_AUDIO_SOUND_KEY_PAIR_H

class LargeGroupAudioSoundKeyPair
{
public:
	enum { NUM_GRIDS = 4 };

	int getGrid(int index);
	bool rva00568920() const;

private:
	char m_pad[0x2C];
	int m_grids[NUM_GRIDS];
};

#endif
