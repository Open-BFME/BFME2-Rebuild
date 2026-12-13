// AIUnitBuilder.h: the skirmish AI's unit and hero production manager, SIZE 0x58, embedded in AIBuilder at +0x38.
// The constructor builds the Rva00506B1B base, then the factory multimap, the constructing list and the army
// percentage table; its table's slot 1 is the per-frame update and slot 2 the reset. Member names are role labels.
#pragma once
#ifndef BFME2_AIUNITBUILDER_H
#define BFME2_AIUNITBUILDER_H

#include <stddef.h>
#include <hash_map>
#include <list>
#include <map>
#include <vector>
#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/NameKeyGenerator.h"
#include "Common/STLTypedefs.h"
#include "GameLogic/SkirmishAI/TacticalAI.h"

class AIBuildable;
class Player;
class SkirmishAI;
struct Rva002A8F24Record;

class AIUnitBuilder : public Rva00506B1B
{
public:
	virtual void rva002C6779();	// slot 1, the per-frame update
	virtual void rva002C61AF();	// slot 2, the reset

	SkirmishAI *getAI();
	Rva002A8F24Record *rva00598016();
	Bool hasNoHeroQueued() const;
	Bool isInFirstPhase();
	void Rva00598052();
	void unRegisterUnitFactory(ObjectID factoryID);
	Int rva00598192(const AsciiString &templateName);
	void rebuildArmyPercentages();
	void manageConstructingList();
	AIBuildable *createBestHeroToBuild();
	AIBuildable *createBestUnitToMake();
	void build();

private:
	_STL::multimap<NameKeyType, ObjectID> m_factories;	// +0x08 factory objects by unit template name key
	_STL::list<AIBuildable *> m_constructingList;	// +0x14
	_STL::hash_map<NameKeyType, Real, rts::hash<NameKeyType> > m_armyPercentages;	// +0x18
	Bool m_armyPercentagesDirty;	// +0x2C
	Player *m_player;	// +0x30
	Bool m_heroQueued;	// +0x34
	Int m_heroIndex;	// +0x38
	_STL::vector<Int> m_pendingHeroIndices;	// +0x3C
	Int m_heroCost;	// +0x48
	_STL::vector<AsciiString> m_heroNames;	// +0x4C
};
typedef char AIUnitBuilderSize[(sizeof(AIUnitBuilder) == 0x58) ? 1 : -1];

#endif
