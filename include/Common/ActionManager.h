// ActionManager holds no data beyond SubsystemInterface. The allocation
// at 0x0022FA6C is 0xC bytes. Its ctor at 0x0041B8B5 calls the base and
// installs its table, whose init, reset and update slots select bare ret.
#pragma once

#include "Common/SubsystemInterface.h"

class ActionManager;
class Coord3D;
class Object;
class Player;
class SpecialPowerModuleInterface;
class SpecialPowerTemplate;

enum AbleToAttackType;
enum CanAttackResult;
enum CanEnterType
{
	CHECK_CAPACITY = 0,
	DONT_CHECK_CAPACITY = 1,
	COMBATDROP_INTO = 2
};

enum CommandSourceType;
enum WeaponSlotType;

// What bfmeGetCanAttackContained hands to each contained object's visit.
struct ContainedAttackQuery
{
	CanAttackResult result;
	ActionManager *manager;
	const Object *victim;
	CommandSourceType commandSource;
	AbleToAttackType attackType;
};

class ActionManager : public SubsystemInterface
{
public:
	ActionManager(); // 0x0041B8B5
	virtual ~ActionManager(); // 0x0041B8C7
	virtual void init() {}
	virtual void reset() {}
	virtual void update() {}
	bool rva0041BA61(const Object *obj);
	// 0x0041CC65: is the position inside the pathfind extent shrunk by the power's cursor radius
	bool rva0041CC65(const SpecialPowerTemplate *power, const Coord3D *pos);
	bool canOverrideSpecialPowerDestination(Object *obj, const Coord3D *pos, int idx, int unused); // 0x0041BB49
	unsigned char Rva0041BB87IsRelated(Object *a, Object *b, int unused);
	unsigned char canFireWeapon(const Object *obj, WeaponSlotType slot, CommandSourceType commandSource); // 0x0041BB26
	bool rva0041BAD2(const Object *obj, const Object *victim, CommandSourceType commandSource, WeaponSlotType slot); // 0x0041BAD2 (fire at an object target; the map has no real name yet)
	bool canFireWeaponAtLocation(const Object *obj, const Coord3D *pos, CommandSourceType commandSource, WeaponSlotType slot, const Object *victim); // 0x0041C085
	bool rva0041C138(const Object *obj, const Object *target, CommandSourceType commandSource);
	CanAttackResult bfmeGetCanAttackContained(const Object *obj, const Object *victim, CommandSourceType commandSource, AbleToAttackType attackType); // 0x0041BFA2
	CanAttackResult getCanAttackObject(const Object *obj, const Object *victim, CommandSourceType commandSource, AbleToAttackType attackType); // 0x0041C6CF
	bool rva0041C79C(const Object *obj, const Object *target, CommandSourceType commandSource, SpecialPowerModuleInterface *module);
	bool rva0041CA9E(const Coord3D *pos, const Coord3D *center, const SpecialPowerTemplate *sp);
	bool rva0041CB10(const Coord3D *pos, const SpecialPowerTemplate *sp);
	bool Rva0041CE27Check(Object *a, Object *b, int unused);
	bool canPlayerGarrison(const Player *player, const Object *target, CommandSourceType commandSource); // 0x0041C21B
	bool canResumeConstructionOf(const Object *object, const Object *b, CommandSourceType commandSource); // 0x0041BF47
	bool canMakeObjectDefector(const Object *obj, const Object *objectToMakeDefector, CommandSourceType commandSource);
	bool canGetRepairedAt(const Object *obj, const Object *repairDock, CommandSourceType commandSource); // 0x0041BBE4 (AIUpdateInterface::privateGetRepaired 0x0026DDBB)
	bool canGetHealedAt(const Object *obj, const Object *healDest, CommandSourceType commandSource); // 0x0041BE93 (AIUpdateInterface::privateGetHealed 0x0026DD89)
	bool canDoSpecialPowerAtObject(const Object *source, const Object *target, CommandSourceType commandSource, const SpecialPowerTemplate *power, unsigned int commandOptions, bool flag); // 0x0041CFCC (GrabPassengerSpecialPower::doSpecialPowerAtObject 0x004C504E)
	bool canDoSpecialPowerAtLocation(const Object *source, const Coord3D *pos, CommandSourceType commandSource, const SpecialPowerTemplate *power, const Object *victim, unsigned int commandOptions, bool flag); // 0x0041D60B
	bool canDoSpecialPower(const Object *source, const SpecialPowerTemplate *power, CommandSourceType commandSource, unsigned int commandOptions, bool flag); // 0x0041CCD5
	bool rva0041D435(const Object *obj, const Object *target, CommandSourceType commandSource);
	bool canEnterObject(const Object *obj, const Object *target, CommandSourceType commandSource, CanEnterType modifier, bool flag, bool *outFlag); // 0x0041C2D0 (the map files it under class BFMEActionManager; every other ActionManager row and the function-local statics of canDoSpecialPowerAtObject/canTransferSuppliesAt say ActionManager)
	bool validateLocationForForbiddenObjects(const Object *obj, const Coord3D *pos, const SpecialPowerTemplate *power); // 0x0041C9F8
	bool Rva0041B94AGet(Object *obj, Object *target, int commandSource); // 0x0041B94A (AIUpdateInterface::privateMoveToObject 0x0026472F)
	bool canTransferSuppliesAt(const Object *obj, const Object *dest);
	bool canConvertObjectToCarBomb(const Object *obj, const Object *objectToConvert, CommandSourceType commandSource);
	bool canHijackVehicle(const Object *obj, const Object *objectToHijack, CommandSourceType commandSource);
	bool canDockAt(const Object *obj, const Object *dockDest, CommandSourceType commandSource, bool checkClearToUse);
	bool rva0041C9C4(const Object *obj, const Coord3D *pos, const SpecialPowerTemplate *power); // 0x0041C9C4 (a ground path to pos must exist when the power asks for one)
	bool canRepairObject(const Object *repairer, const Object *target, CommandSourceType commandSource); // 0x0041CE99 (DozerAIUpdate::update 0x00489800 and privateRepair 0x00488AC9 call it)
};

typedef char ActionManagerSize[(sizeof(ActionManager) == 0xC) ? 1 : -1];

extern ActionManager *TheActionManager; // 0x00E030E8
