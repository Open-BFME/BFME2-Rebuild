// CastleBehavior.h: the module that owns a castle plot's structure, its packed
// state and the objects built inside it. SIZE 0xB0.
// Target facts: ctor 0x003983D4 runs FoundationAIUpdate's ctor, then the
// CreateModuleInterface at +0x30 (pure table 0x0084EF80), then its own five tables
// (primary 0x0081A780, the dtor 0x0039857D restores them). Members follow that
// dtor's teardown: five vectors at +0x50/+0x5C/+0x68/+0x74/+0x80, the set at
// +0x8C, the AsciiString at +0x98 and the map at +0xA0. onCapture 0x00396A17 is
// slot 9 of the primary table, getCampDiameter 0x00396E92 reads the module
// data's camp-diameter vector at +0x5C.
#pragma once
#ifndef BFME2_CASTLEBEHAVIOR_H
#define BFME2_CASTLEBEHAVIOR_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/Vector.h"
#include <set>
#include <map>
#include "GameLogic/Module/FoundationAIUpdate.h"
#include "GameLogic/Module/CreateModule.h"
#include "GameLogic/Module/CastleBehaviorModuleData.h"

class Thing;
class ModuleData;
class Player;
class Object;
class DamageInfo;
class PolygonTrigger;
class BuildListInfo;
class UpgradeTemplate;
class ModelConditionFlags;

class ObjectTypes;

class CastleBehavior : public FoundationAIUpdate, public CreateModuleInterface
{
public:
	CastleBehavior(Thing *thing, const ModuleData *moduleData);
	virtual ~CastleBehavior();
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	static void GetAssetList(const CastleBehaviorModuleData *data, Int assets, Int context);

	// BehaviorModuleInterface slot 3: the CreateModuleInterface base (null-checked).
	virtual CreateModuleInterface *getCreate();

	// CreateModuleInterface at +0x30 (table 0x0081A680).
	virtual void onCreate();
	virtual void onBuildComplete();
	virtual void vslot02() {}
	virtual Bool shouldDoOnBuildComplete() const { return true; }

	virtual void onCapture(Player *oldPlayer, Player *newPlayer);
	virtual NameKeyType getModuleNameKey() const;
	virtual UpdateSleepTime update();

	Real getCampDiameter(const Player *player);
	// The ledger spells the result void *: the army key of the owner's nearest object that has a living world army ID,
	// or NULL.
	void *GetArmyIDFromClosestObject();
	// Behavior slot 45 resolves the loaded side at the owner position.
	virtual void mapLoadPostProcess(const Dict *properties);
	// Snapshot slot 1 at 0x003956E8 also removes the owner from the pathfinder when the castle state at +0x34 is nonzero.
	virtual void loadPostProcess();

	// BehaviorModuleInterface slot 46 (the table stored at +0xC): stores the living-world army ID at +0x9C and passes
	// it to the keep and every owned object.
	virtual void slot46(Int armyID);

protected:
	virtual const char *GetSnapshotName() const;
	// Primary slot 3 transfers the castle state and owned objects.
	virtual void xfer(Xfer *xfer);

public:
	void registerOwnedObject(Object *object);
	Object *createOwnedObject(const ThingTemplate *templateToBuild);
	Int apply(Int (__cdecl *check)(Object *, Int), Int argument);
	void rva00398E4A(DamageInfo *damageInfo);
	static NameKeyType rva0003955DA();
	void rva00397357(const UpgradeTemplate *upgrade);	// Hands the upgrade on to the castle (CastleUpgrade::upgradeImplementation)
	static Module *rva000395708(Object *object);	// The object's CastleMemberBehavior module
	Bool rva003962E7(Int key, Int);			// Does the packed-object map hold any key other than this one
	void rva003993F2(Bool flag);				// Builds and registers the side's build list structures

	void playEvaEventsForCastlePacking();
	Bool checkForAutoPack();
	Object *buildCastleStructure(BuildListInfo *info, Bool flag);
	void applyUpgradeToFoundations(_STL::vector<ObjectID> *ids, const UpgradeTemplate *upgrade);
	void setModelConditionStateOnCastle(const ModelConditionFlags &clearFlags, const ModelConditionFlags &setFlags);
	Object *buildOnFoundationIndex(const ThingTemplate *tmpl, Int index, Bool force);
	void initiateUnpack(Bool instant, const ThingTemplate *tmpl);
	Bool checkForInstantUnPack();
	void initiatePack();
	void pack();
	void unpack(Bool instant);
	void updateCrewRelease();
	void teleportStragglersFromWallToGround(Bool onlyHigh);
	void updateAutoCapture();

	// The +0x80 vector's clear: retail calls it as a member on this (0x00397E50),
	// unlink-then-delete per entry. Its row belongs to a placeholder class.
	void clearPackedList();

	Bool rva003977F6(ObjectTypes *types);		// Does any owned or packed object's template belong to the list
	void rva0039792B();						// Adds the owned and packed objects to the pathfinder map
	void rva00395EB8(Object *object);			// Releases a crew member: no producer, not held, selectable again
	void rva00395F0B(Object *object);			// Holds a crew member: the castle as producer, held, unselectable
	void rva00397B03(ObjectStatusTypes status, Bool set);	// Sets or clears a status on the keep and the structures

	// Unpacking: the state is 4 once the castle stands. The template's price is withdrawn and remembered
	// at +0x4C.
	Bool isUnpacked() const;
	Bool canUnpack(Bool checkTimer);
	Bool isPlayerAllowedToCapture(Player *player, Int castleType);
	Bool isPlayerAllowedToPackOrUnpack(Player *player, Int castleType);
	Bool canPlayerUnpackTemplate(Player *player, const ThingTemplate *tmpl);
	Int chargeUnpackCost(const ThingTemplate *tmpl);
	Real getUnpackReadyPercent() const;		// How far the unpack delay has run while packed
	Real getMaxCastleRadius() const;		// MaxCastleRadius, or 0 without module data
	NameKeyType getCastleTemplateKey();		// The module data's castle template key for the controlling player
	Bool hasCastleForPlayerSide(Player *player, Int);	// The side has a CastleToUnpackForFaction entry
	Int getUnpackCost(Player *player);		// The side's price, or 99999999 while the player is under the entry's count
	Bool canPlayerAffordUnpack(Player *player);

	// The castle's dynamic trigger areas (+0x80).
	PolygonTrigger *getPackTrigger(UnsignedInt index);		// NULL past the end
	void makeTriggerName(AsciiString *name, Int index);	// "Dynamic_<template>_of_id_<id>_at_index_<index>"
	void onTriggerExited(Object *object);					// An object leaving loses INSIDE_CASTLE and its +0x8C entry

	// Foundations: whether one (a defense foundation for an FS_BASE_DEFENSE template) is free while
	// unpacked, and how many hold a structure.
	Bool hasFreeFoundation(const ThingTemplate *tmpl);
	Int countBuiltFoundations();
	Int countBuiltDefenseFoundations();
	Int countAllBuiltFoundations();
	void setArmyIDOnObjects(_STL::vector<ObjectID> *ids, Int armyID);
	// Building on a foundation (unless it holds a structure, or its member's keep stands and force is off),
	// and on the closest (mode 0) or farthest (mode 1) free one.
	static Object *buildOnFoundation(ObjectID keepID, ObjectID foundationID, const ThingTemplate *tmpl, Bool force);
	Object *buildOnClosestFoundation(const ThingTemplate *tmpl, const Coord3D *pos, Int mode);
	// Whether the ID is the keep's, an object inside the castle (+0x8C), a structure's or a crew member's.
	Bool isPartOfCastle(ObjectID id);

	const CastleBehaviorModuleData *getCastleBehaviorModuleData() const { return static_cast<const CastleBehaviorModuleData *>(getModuleData()); }

	Int m_castleState;									// Castle registration assigns this state and post-load pathfinding tests it.
	ObjectID m_38;								// 0x38 the CASTLE_KEEP object
	Bool m_3C;									// 0x3C
	Bool m_3D;									// 0x3D
	Real m_40;									// 0x40
	Bool m_44;									// 0x44
	Int m_48;									// 0x48
	Real m_4C;									// 0x4C
	_STL::vector<ObjectID> m_50;				// 0x50
	_STL::vector<ObjectID> m_5C;				// 0x5C
	_STL::vector<ObjectID> m_68;				// 0x68
	_STL::vector<ObjectID> m_74;					// 0x74
	_STL::vector<PolygonTrigger *> m_packTriggers;					// 0x80
	_STL::set<ObjectID> m_8C;					// 0x8C the owned-object set
	AsciiString m_98;							// 0x98
	Int m_9C;									// 0x9C
	_STL::map<Int, Object *> m_A0;				// 0xA0 the packed-object map
};
// SIZE 0xB0

#endif
