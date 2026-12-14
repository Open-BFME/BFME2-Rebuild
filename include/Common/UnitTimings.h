// UnitTimings.h: BFME II's unit-timing benchmark state. Zero Hour's header of this name only holds the
// DO_UNIT_TIMINGS switch and keeps the state as loose globals in GameLogic.cpp; BFME II gathers it in one
// static object, TheTimingLog; the name follows the "TimingLog" file its benchmark writes. GameLogic
// constructs it and runs its benchmark step. SIZE 0x98: the constructor's last store reaches the end, and
// the next global the code references starts there. Command-line switches set the first byte; while it
// is set, the flat terrain skips its own frame update. The rest stays opaque until a function that reads
// it is written.
#pragma once
#ifndef BFME2_UNITTIMINGS_H
#define BFME2_UNITTIMINGS_H

#include <stddef.h>
#include "Common/GameType.h"

class TimingLog
{
public:
	Bool m_enabled;								// a timing switch was given
	UnsignedByte m_unk0x01[0x97];
};
typedef char TimingLogSize[(sizeof(TimingLog) == 0x98) ? 1 : -1];

extern TimingLog TheTimingLog;

#endif
