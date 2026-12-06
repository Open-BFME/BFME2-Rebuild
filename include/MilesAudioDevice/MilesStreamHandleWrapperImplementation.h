#pragma once
#include <windows.h>

// Critical-section owner whose lock can be bypassed through m_unsynchronized.
struct MilesStreamSyncObject
{
	char m_gap[0x8];
	CRITICAL_SECTION m_section;
	bool m_unsynchronized;
};

class Rva0010F24F
{
public:
	void rva0010F24F();

private:
	MilesStreamSyncObject *m_sync;
	bool m_held;
};

class Rva0010F26E
{
public:
	void rva0010F26E();

private:
	MilesStreamSyncObject *m_sync;
	bool m_held;
};

// Wraps the event handle a Miles stream worker waits on.
class MilesStreamHandleWrapperImplementation
{
public:
	void rva0010F110();

private:
	char m_gap[0x18];
	HANDLE m_handle;
};
