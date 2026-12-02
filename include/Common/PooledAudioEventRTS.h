#pragma once

#include "Common/AudioEventRTS.h"

// The deleting destructor thunk adjusts the counted base back to the event.
class PooledAudioEventRTS : public AudioEventRTS, public AtomicRefCounted
{
};

typedef char PooledAudioEventRTSSize[(sizeof(PooledAudioEventRTS) == 0x90) ? 1 : -1];
