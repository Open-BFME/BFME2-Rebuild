// AiOrdersManager.h: the manager of the AI's group orders (TheAiOrdersManager).
// Target facts: TheAiOrdersManager is a pointer at VA 0x00E01E18
// (?TheAiOrdersManager@@3PAVAiOrdersManager@@A in symbols.json). Player's
// per-object callbacks 0x002AA264 and 0x002AA27A (the iterate wrappers 0x002ABAA6
// and 0x002ABAB3) load it and call rva0035519E(object ID) and clearOrders(2,
// object ID). Both methods look the ID up through 0x0035516C and forward to the
// found entry. The recovered layout includes the subsystem and snapshot bases
// followed by the order registry.
#pragma once
#ifndef BFME2_AIORDERSMANAGER_H
#define BFME2_AIORDERSMANAGER_H

#include <hash_map>

#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class GroupOrder;

class AiOrdersManager : public SubsystemInterface, public Snapshot
{
public:
	virtual void reset();
	void addOrderToObjectQueues(Int mode, GroupOrder *order);
	void registerOrder(Int mode, GroupOrder *order);
	void clearOrders(Int unk, Int objectID);
	void rva0035519E(Int objectID);
	void rva003551EA(Int objectID) const;			// (Player::rva002AABBC 0x002AABBC calls it for every object of the current selection)

protected:
	virtual const char *GetSnapshotName() const;

private:
	typedef _STL::hash_map<Int, GroupOrder *, _STL::hash<Int>, _STL::equal_to<Int> > OrderMap;

	OrderMap m_orders;
};

extern AiOrdersManager *TheAiOrdersManager;		// VA 0x00E01E18

#endif
