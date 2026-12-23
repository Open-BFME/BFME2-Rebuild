#pragma once
#include <stddef.h>
#include "GameLogic/PartitionFilter.h"

class PartitionFilterLiveMapEnemies : public PartitionFilter
{
public:
	PartitionFilterLiveMapEnemies(const Object *obj) : m_obj(obj) {}
	virtual bool allow(Object *);
	virtual int getPlayerMask();
	const Object *m_obj;
};


typedef char PartitionFilterLiveMapEnemiesSize[(sizeof(PartitionFilterLiveMapEnemies) == 12) ? 1 : -1];
typedef char PartitionFilterLiveMapEnemiesObjectOffset[(offsetof(PartitionFilterLiveMapEnemies, m_obj) == 8) ? 1 : -1];
