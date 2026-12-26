#pragma once
#include "GameLogic/Module/UpdateModule.h"
#include "GameLogic/Module/ProjectileUpdateInterface.h"
#include "GameLogic/Module/CollideModule.h"
#include "Common/Coord3D.h"
#include "Common/ObjectIDListType.h"
#include "Common/Vector.h"
#include "GameLogic/WeaponTemplate.h"
// Stands in for WeaponTemplate in the launch interface, whose recorded name has this placeholder type.
class Rva002CBA7C : public WeaponTemplate {};
class BezierProjectileBehavior : public UpdateModule,public ProjectileUpdateInterface,public CollideModuleInterface
{
public:
 BezierProjectileBehavior(Thing *,const ModuleData *);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	static ModuleData *friend_newModuleData(INI *ini);
 virtual ~BezierProjectileBehavior();
 virtual NameKeyType getModuleNameKey() const;
 virtual UpdateSleepTime update();
 virtual void projectileLaunchAtObjectOrPosition(Object *,const Coord3D *,Object *,int,int,const Rva0045B936Arg *,Rva002CBA7C *,const Matrix3D *);
 virtual bool rva0045CD6E(Object *);
 virtual unsigned char rva004A768A() const;
 virtual int getLauncherID() const;
 virtual void rva0045B4E2(int);
 virtual CollideModuleInterface *getCollide() { return this; }
 virtual ProjectileUpdateInterface *getProjectileUpdateInterface() { return this; }
 virtual void onCollide(Object *other, const Coord3D *location, const Coord3D *normal);
 virtual Bool wouldLikeToCollideWith(const Object *other) const;
 virtual Bool isHijackedVehicleCrateCollide() const { return false; }
 virtual Bool isCarBombCrateCollide() const { return false; }
 virtual Bool isRailroad() const { return false; }
 virtual Bool isSalvageCrateCollide() const { return false; }
 virtual void projectileFireAtObjectOrPosition(Object *,const Coord3D *);
 void rva0045C026();
 Int bfmeCost() const;
protected:
 virtual const char *GetSnapshotName() const;
 virtual void xfer(Xfer *);
 ObjectID m_launcherID;						// 0x28
 Coord3D m_launchPos;							// 0x2C
 ObjectID m_victimID;							// 0x38
 const WeaponTemplate *m_weapon;				// 0x3C
 const WeaponTemplate *m_40;				// 0x40 the detonation weapon, saved by name
 _STL::vector<Coord3D> m_flightPath;
 Coord3D m_flightPathStart;						// 0x50
 Coord3D m_flightPathEnd;						// 0x5C
 Real m_flightPathSpeed;						// 0x68
 Int m_flightPathSegments;						// 0x6C
 Int m_currentFlightPathStep;					// 0x70
 UnsignedInt m_extraBonusFlags;				// 0x74 the launcher's weapon bonus condition
 Int m_bounceCount;							// 0x78
 ObjectIDList m_unk0x7C;						// 0x7C
 Bool m_unk0x80;								// 0x80
 Real m_unk0x84;								// 0x84
};
// SIZE 0x88
