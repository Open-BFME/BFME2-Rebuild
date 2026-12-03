#pragma once

#include <windows.h>

class AssetNameTable;

class AssetManagerImpl
{
public:
	void SetMemoryBudget(unsigned int low, int high);

private:
	HANDLE m_workerThread;
	DWORD m_workerThreadId;
	bool m_stopWorker;
	unsigned char m_unrecoveredFirstTable[0x17];
	unsigned int m_loadedBytesLow;
	int m_loadedBytesHigh;
	unsigned int m_budgetLow;
	int m_budgetHigh;
	unsigned int m_unrecoveredWord;
	CRITICAL_SECTION m_registryLock;
	unsigned char m_unrecoveredRegistry[0x1C];
	CRITICAL_SECTION m_queueLock;
	unsigned char m_unrecoveredQueuesAndSets[0x174];
	bool m_laneEnabled[3];
	AssetNameTable *m_names;
};

typedef char AssetManagerImplSize[(sizeof(AssetManagerImpl) == 0x1FC) ? 1 : -1];
