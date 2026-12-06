#pragma once

#include "Common/AtomicRefCounted.h"
#include "Common/AudioEventRef.h"

// The allocator establishes the record size. The sound-list queries read the
// pooled event reference, and the destructor releases the same reference.
class PlayingAudio : public AtomicRefCounted
{
public:
	virtual ~PlayingAudio();

	AudioEventRTS *getAudioEvent() const { return m_audioEventRTS.get(); }

private:
	char m_earlyFields[0x1c - sizeof(AtomicRefCounted)];
	PooledAudioEventRTSRef m_audioEventRTS;
	char m_lateFields[0x50 - 0x20];
};

class PlayingAudioRef
{
public:
	PlayingAudio *operator->() const { return m_audio; }

private:
	PlayingAudio *m_audio;
};

typedef char PlayingAudioSize[sizeof(PlayingAudio) == 0x50 ? 1 : -1];
