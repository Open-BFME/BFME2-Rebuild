// AISideBuildList.h: one side's build list (the AI data's SideInfo chain).
// Target facts: AISideBuildList::addInfo 0x002FD766 (43 bytes) takes the list
// head at +0x08. An empty list takes the new entry as its head; otherwise the
// entry is appended after the last one by following BuildListInfo's link at
// +0x2C, and the new entry's link is cleared.
#pragma once
#ifndef BFME2_AISIDEBUILDLIST_H
#define BFME2_AISIDEBUILDLIST_H

#include "Common/AsciiString.h"
#include "Common/GameType.h"

class BuildListInfo;

class AISideBuildList
{
public:
	AISideBuildList(AsciiString side);				// 0x002FE05D
	virtual ~AISideBuildList();						// 0x002FE0A5, deletes the entry chain
	void addInfo(BuildListInfo *info);

	AsciiString m_side;								// +0x04, the faction the list belongs to
	BuildListInfo *m_head;							// +0x08, first entry of the chain
	AISideBuildList *m_next;						// +0x0C, the chain TAiData::m_sideBuildLists heads
};

#endif
