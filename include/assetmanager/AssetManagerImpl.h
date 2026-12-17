// AssetManagerImpl.h: the asset manager object behind the free functions of
// assetmanager.h. One object (built by AssetManagerImpl's constructor and
// published through TheQ1Receiver) carries the asset registry, the load
// queues and the worker thread. The ledger files its members under three
// class names, so they form one chain of classes over one layout:
// AssetManagerImpl (the layout, its construction and teardown), AssetRegistry
// (the registry and the worker) and Q1Receiver0134FAAC (the lanes and the
// queue scheduling).
//
// Target facts:
// - The constructor 0x00624DB0 stores the _beginthread handle at +0, enables
//   lanes 0 and 1 (+0x1F4, +0x1F5) but not lane 2 (+0x1F6) and creates the
//   name table at +0x1F8; the worker publishes its thread id at +4 and runs
//   until the stop flag at +8 is set.
// - Disable of lane 0 waits until the worker reports idle through
//   g_q1Flag0134FAA8.
#pragma once

#include <windows.h>

class AssetNameTable;

class AssetManagerImpl
{
public:
	void SetMemoryBudget(unsigned int low, int high);
	unsigned char bfmeMarkXS(int lane) const;

protected:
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

class AssetRegistry : public AssetManagerImpl
{
public:
	bool Render_Obj_Exists_Impl(const char *name);
	void Begin(unsigned int flags);
};

class Q1Receiver0134FAAC : public AssetRegistry
{
public:
	void Enable(int lane);
	void Disable(int lane);
};

extern Q1Receiver0134FAAC *TheQ1Receiver;
extern volatile bool g_q1Flag0134FAA8;

// The lowercase hash of an asset name (the name table's bucket hash).
unsigned int calcHashForLowercaseString(const char *name);
