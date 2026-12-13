// LargeGroupAudioSoundKeyPair: one Sound block of a LargeGroupAudioMap, owning the
// per-grid cell tables that duck neighbouring sounds.
#pragma once
#ifndef BFME2_LARGE_GROUP_AUDIO_SOUND_KEY_PAIR_H
#define BFME2_LARGE_GROUP_AUDIO_SOUND_KEY_PAIR_H

class HostClass005C815B;

class LargeGroupAudioSoundKeyPair
{
public:
	enum { NUM_GRIDS = 4 };

	int getGrid(int index);
	bool rva00568920() const;
	void rva00568939(int id);

private:
	struct DuckingEntry
	{
		char m_pad[8];
		float m_weight;
		int m_id;
		bool m_applied;
	};

	char m_pad[0x14];
	DuckingEntry *m_entriesBegin;
	DuckingEntry *m_entriesEnd;
	char m_pad1C[0x10];
	HostClass005C815B *m_grids[NUM_GRIDS];
};

#endif
