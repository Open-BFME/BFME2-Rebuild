#pragma once
#include "GameLogic/Module/UpdateModule.h"
#include "GameLogic/Module/ProjectileUpdateInterface.h"
#include "GameLogic/Module/CollideModule.h"
#include "Common/Coord3D.h"
class BezierProjectileBehavior : public UpdateModule,public ProjectileUpdateInterface,public CollideModuleInterface
{
public:
 BezierProjectileBehavior(Thing *,const ModuleData *);
	static ModuleData *friend_newModuleData(INI *ini);
 virtual ~BezierProjectileBehavior();
 virtual NameKeyType getModuleNameKey() const;
 virtual UpdateSleepTime update();
 virtual void projectileLaunchAtObjectOrPosition(Object *,const Coord3D *,Object *,int,int,const Rva0045B936Arg *,Rva002CBA7C *,const Matrix3D *);
 virtual bool rva0045CD6E(Object *);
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
protected:
 virtual const char *GetSnapshotName() const;
 virtual void xfer(Xfer *);
 ObjectID m_launcherID;						// 0x28
 Coord3D m_launchPos;							// 0x2C
 ObjectID m_victimID;							// 0x38
 const WeaponTemplate *m_weapon;				// 0x3C
 Rva002CBA7C *m_40;				// 0x40 the detonation weapon helper
 unsigned char m_unk0x44[0x30];					// 0x44 the flight path vector and its endpoints
 UnsignedInt m_extraBonusFlags;				// 0x74 the launcher's weapon bonus condition
 Int m_bounceCount;							// 0x78
 unsigned char m_unk0x7C[0xC];					// 0x7C
};
// SIZE 0x88
