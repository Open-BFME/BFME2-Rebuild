#pragma once
#include "GameLogic/PartitionFilter.h"

class PartitionFilterLiveMapEnemies : public PartitionFilter
{
public:
	PartitionFilterLiveMapEnemies(const Object *obj) : m_obj(obj) {}
	virtual bool allow(Object *);
	virtual int getPlayerMask();
	const Object *m_obj;
};

