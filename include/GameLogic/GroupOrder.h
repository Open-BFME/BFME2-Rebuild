// GroupOrder.h: an order given to a whole AI group, saved with the group.
#pragma once
#ifndef BFME2_GROUPORDER_H
#define BFME2_GROUPORDER_H

#include <stddef.h>
#include <vector>

#include "Common/Coord3D.h"
#include "Common/GameType.h"
#include "Common/Snapshot.h"

class Xfer;

// The command a group order hands to each member; the order writes its goal position into it.
struct GroupOrderCommand
{
	UnsignedByte m_unk0x00[0x14];
	Coord3D m_position;
};

class GroupOrder : public Snapshot
{
	friend class AiOrdersManager;
public:
	GroupOrder();
	GroupOrder(const GroupOrder &that);
	virtual ~GroupOrder();

	virtual void memberRemoved(ObjectID id) = 0;
	virtual Bool memberUpdate(ObjectID id) = 0;
	virtual void slot06(Int value) = 0;
	virtual void slot07Set(Int value);
	virtual Coord3D *getDestination(Int index) = 0;
	virtual Bool isNearDestination(const Coord3D *pos);
	virtual Int getFormationID();
	virtual Bool slot11Command(Int *messageType, GroupOrderCommand *command) = 0;
	virtual NameKeyType getClassKey() = 0;
	virtual GroupOrder *clone() = 0;

protected:
	virtual void loadPostProcess();
	virtual void xfer(Xfer *xfer);

	_STL::vector<ObjectID> m_members;
	UnsignedInt m_orderID;
	Int m_unk0x14;
};

typedef char GroupOrderSize[(sizeof(GroupOrder) == 0x18) ? 1 : -1];

#endif
