// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#include <windows.h>

class MilesAudioManager;

// Streams audio files into memory on a worker thread. Only the members the
// functions written so far touch; the gaps are fields not yet recovered.
class AudioFileCache
{
public:
	void stopThread();
	DWORD threadMain();

private:
	char m_gap[0x48];
	HANDLE m_thread;
	bool m_shutdown;
	MilesAudioManager *m_owner;
};
