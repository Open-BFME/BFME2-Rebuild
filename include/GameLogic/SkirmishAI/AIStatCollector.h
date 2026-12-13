// AIStatCollector.h: per-player statistics collector owned by SkirmishAIManager.
// Retail allocates 0x38 bytes and stores each player's collector in the manager's map.
#pragma once
#ifndef BFME2_AISTATCOLLECTOR_H
#define BFME2_AISTATCOLLECTOR_H

#include "Common/GameType.h"
#include "Common/Xfer.h"
#include "GameLogic/SkirmishAI/SkirmishAIManager.h"

class Object;
class Coord3D;
class AIStructureCluster;

class AIStructureClusterSet
{
public:
	Coord3D *getClusterCenter(Coord3D *center, Int index);
	Int getClusterObjectCount(Int index);

	unsigned char m_unk0x00[0x10];
	_STL::vector<AIStructureCluster *> m_clusters;
};

// One listener notified by the collector when objects it tracks change.
class AIStatReceiver
{
public:
	virtual void onRegister(Object *object, Int flags) = 0;
	virtual void onUnRegister(Object *object) = 0;

	Int m_unRegisterMask;
	Int m_registerMask;
};

class AIStatCollector : public Rva002A8F24Record
{
public:
	void DoXfer(Xfer *xfer, Xfer::Version *version);
	void Register(Object *object);
	void Register(Object *object, Int flags);
	void UnRegister(Object *object);
	void registerMatching(Object *object, Int mask);
	void unRegisterMatching(Object *object, Int mask);
	void addInfoReceiver(AIStatReceiver *receiver);
	void removeInfoReceiver(AIStatReceiver *receiver);

	AIStructureClusterSet *m_structureClusters;
	unsigned char m_unk0x14[0x18];
	_STL::vector<AIStatReceiver *> m_infoReceivers;
};

typedef char AIStatCollectorSizeCheck[(sizeof(AIStatCollector) == 0x38) ? 1 : -1];

#endif
