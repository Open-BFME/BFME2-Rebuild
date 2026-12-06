#pragma once

#include "Common/GameType.h"
#include "Common/PlayerList.h"

class CellAndObjectIntersection;
class PartitionDirtyListOwner;
class ShroudManagerCell;
class ShroudManagerImpl;
class ShroudGhostClient;
class ShroudObjectClient;

// The shroud manager's per-object state, called ShroudManager::Data in WorldBuilder.
enum ObjectShroudStatus
{
	OBJECTSHROUD_INVALID,
	OBJECTSHROUD_CLEAR,
	OBJECTSHROUD_PARTIAL_CLEAR,
	OBJECTSHROUD_FOGGED,
	OBJECTSHROUD_SHROUDED
};

class PartitionData
{
public:
	void makeDirty();
	void bfmeGoCDE();		// the ledger's spelling: unhooks the data from its client, or frees it when it has none
	void friend_updateCellsTouched();
	ObjectShroudStatus getShroudedStatus(Int playerIndex);
	Char EverSeenByPlayer(Int playerIndex);

private:
	void UpdateCellsTouched();

	friend class PartitionDirtyListOwner;
	friend class ShroudManagerCell;
	friend class ShroudManagerImpl;

	PartitionDirtyListOwner *m_owner;
	ShroudObjectClient *m_object;
	ShroudGhostClient *m_ghost;
	PartitionData **m_prevLink;
	PartitionData *m_next;
	PartitionData **m_prevDirtyLink;
	PartitionData *m_nextDirty;
	CellAndObjectIntersection *m_coiArray;
	Int m_coiInUseCount;
	ObjectShroudStatus m_shroudedness[MAX_PLAYER_COUNT];
	ObjectShroudStatus m_shroudednessPrevious[MAX_PLAYER_COUNT];
	Char m_everSeen[MAX_PLAYER_COUNT];
	Byte m_revealState[0x40];
	Bool m_cellsDirty;
};

typedef char PartitionDataSize[(sizeof(PartitionData) == 0x11c) ? 1 : -1];

// Links one PartitionData to one shroud cell; each side keeps its own list of these.
class CellAndObjectIntersection
{
private:
	friend class ShroudManagerCell;

	ShroudManagerCell *m_cell;
	PartitionData *m_module;
	CellAndObjectIntersection *m_prevIntersection;
	CellAndObjectIntersection *m_nextIntersection;
};

class PartitionDirtyListOwner
{
public:
	void prependDirtyModule(PartitionData *node);

private:
	Byte m_prefix[0x34];
	PartitionData *m_dirtyHead;
};
