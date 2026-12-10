// MoveToFormationGroupOrder.h: a group order that moves its members to one destination in formation.
#pragma once
#ifndef BFME2_MOVETOFORMATIONGROUPORDER_H
#define BFME2_MOVETOFORMATIONGROUPORDER_H

#include "Common/StaticNameKey.h"
#include "GameLogic/GroupOrder.h"

class MoveToFormationGroupOrder : public GroupOrder
{
public:
	MoveToFormationGroupOrder();
	MoveToFormationGroupOrder(const MoveToFormationGroupOrder &that);
	virtual ~MoveToFormationGroupOrder();

	virtual void memberRemoved(ObjectID id);
	virtual Bool memberUpdate(ObjectID id);
	virtual void slot06(Int value);
	virtual void slot07Set(Int value);
	virtual Coord3D *getDestination(Int index);
	virtual Bool isNearDestination(const Coord3D *pos);
	virtual Int getFormationID();
	virtual Bool slot11Command(Int *messageType, GroupOrderCommand *command);
	virtual NameKeyType getClassKey();
	virtual GroupOrder *clone();

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	Int m_formationID;
	Coord3D m_destination;
	Real m_unk0x28;
	Bool m_attackMove;
	UnsignedByte m_pad0x2D[3];
	UnsignedByte m_memberGoals[0x14];
	Bool m_unk0x44;
};

extern StaticNameKey TheKey_MoveToFormationGroupOrder;

typedef char MoveToFormationGroupOrderSize[(sizeof(MoveToFormationGroupOrder) == 0x48) ? 1 : -1];

#endif
