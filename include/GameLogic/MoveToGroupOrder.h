// MoveToGroupOrder.h: a group order that moves its members to one destination.
#pragma once
#ifndef BFME2_MOVETOGROUPORDER_H
#define BFME2_MOVETOGROUPORDER_H

#include "Common/StaticNameKey.h"
#include "GameLogic/GroupOrder.h"

class MoveToGroupOrder : public GroupOrder
{
public:
	MoveToGroupOrder();
	MoveToGroupOrder(const MoveToGroupOrder &that);
	virtual ~MoveToGroupOrder();

	virtual void memberRemoved(ObjectID id);
	virtual Bool memberUpdate(ObjectID id);
	virtual void slot06(Int value);
	virtual void slot07Set(Int value);
	virtual Coord3D *getDestination(Int index);
	virtual Bool isNearDestination(const Coord3D *pos);
	virtual Bool slot11Command(Int *messageType, GroupOrderCommand *command);
	virtual NameKeyType getClassKey();
	virtual GroupOrder *clone();

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	Coord3D m_destination;
	Bool m_attackMove;
	Bool m_unk0x25;
	UnsignedByte m_pad0x26[2];
	UnsignedByte m_memberGoals[0x14];
	Int m_unk0x3C;
};

extern StaticNameKey TheKey_MoveToGroupOrder;

typedef char MoveToGroupOrderSize[(sizeof(MoveToGroupOrder) == 0x40) ? 1 : -1];

#endif
