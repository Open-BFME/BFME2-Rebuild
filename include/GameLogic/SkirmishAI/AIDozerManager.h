// AIDozerManager.h: the dozer bookkeeping of one skirmish AI player, a plain class with no virtual table.
// AIBuilder holds one as a member. It keeps two ObjectID lists (the dozers, then a second dozer list whose
// length preEmptivelyBuildDozers compares with the first), the name of the dozer template, the owning player
// and a flag that lets buildDozer queue a dozer before the AI's phase has advanced.
#pragma once
#ifndef BFME2_AIDOZERMANAGER_H
#define BFME2_AIDOZERMANAGER_H

#include <list>
#include "Common/AsciiString.h"
#include "Common/GameType.h"

class Object;
class Player;
class Xfer;

extern template std::list<ObjectID>::iterator std::list<ObjectID>::erase(std::list<ObjectID>::iterator);

class AIDozerManager
{
public:
	void buildDozer(Object *factory);	// queues the dozer template on a factory whose queue is empty or holds only a non-unit/hero entry
	void DoXfer(Xfer *xfer);
	void unRegisterDozer(Object *object, Bool dead);

	std::list<ObjectID> m_unk0x00;	// the dozers; the only list DoXfer saves
	std::list<ObjectID> m_unk0x04;
	AsciiString m_dozerTemplateName;	// findTemplate's key in buildDozer
	Player *m_player;
	Bool m_buildBeforeFirstPhase;
	unsigned char m_unk0x11[11];
};
typedef char AIDozerManagerSize[(sizeof(AIDozerManager) == 28) ? 1 : -1];

#endif
