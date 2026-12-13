// PartitionManagerImpl.h: the implementation object PartitionManager forwards to
// (PartitionManager::m_impl). Only the members the forwarders call are declared.
#pragma once
#include "Common/GameType.h"
#include "GameLogic/ObjectIterator.h"

class Object;
class Coord3D;
class PartitionFilter;
class Xfer;
struct Region3D;
struct PartitionDistanceRange;

class PartitionManagerImpl
{
public:
	void handle();
	void setExtent(const Region3D *extent);
	void SetTreeDepth(UnsignedInt depth);
	void registerObject(Object *object);
	void unregisterObject(Object *object);
	Object *getClosestObject(const Coord3D *pos, Real maxDist, const PartitionDistanceRange *range,
		Int distanceType, PartitionFilter *filter);
	ObjectIterator getObjectsInRange(const Coord3D *pos, Real maxDist, const PartitionDistanceRange *range,
		Int distanceType, PartitionFilter *filter, Int order);
	void xfer(Xfer *xfer);
};
