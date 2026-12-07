// ItemOwner.h: a counted-down owner of heap-allocated items kept in a pointer vector.
// Original names not recovered.
#pragma once
#ifndef BFME2_ITEMOWNER_H
#define BFME2_ITEMOWNER_H

#include <vector>
#include "Common/GameType.h"

class ItemBase
{
public:
	ItemBase(const ItemBase &other);
	~ItemBase();

	virtual void update();

private:
	Byte m_baseData[0x54];
};

class OwnedItem : public ItemBase
{
public:
	OwnedItem(const OwnedItem &other);
	~OwnedItem();

private:
	Int m_first;
	Int m_second;
	Byte m_flags[4];
};

class ItemOwnerBase
{
public:
	virtual void reset();
};

class ItemOwner : public ItemOwnerBase
{
public:
	void clearItems();
	void copyItems(const ItemOwner &other);

private:
	_STL::vector<OwnedItem *> m_items;	// +0x04
};

#endif
