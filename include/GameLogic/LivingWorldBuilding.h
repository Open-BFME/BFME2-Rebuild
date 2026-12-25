#pragma once

#include "Common/Coord2D.h"
#include "Common/Snapshot.h"
#include "Common/Vector.h"
#include "GameLogic/ArmySummaryEntry.h"
#include "GameLogic/LivingWorldTurnObserver.h"

class BuildingNuggetView;
class UpgradeTroopsCounter;
class LivingWorldBuildingTemplate;
class LivingWorldPlayer;
class LivingWorldRegion;
class LivingWorldBuilding;
class LivingWorldBuildingObserver;
class Rva0052B278;

// The observer may unregister itself during a callback. The list keeps the next index.
class LivingWorldBuildingObserverList
{
public:
    // With the observer forward declared, VC++ uses four words for each member pointer.
    typedef void (LivingWorldBuildingObserver::*Notify)(LivingWorldBuilding *);
    typedef void (LivingWorldBuildingObserver::*OwnershipNotify)(LivingWorldBuilding *, Int);

    struct Call
    {
        Notify notify;
        LivingWorldBuilding *building;
        void operator()(LivingWorldBuildingObserver *observer) const;
    };

    struct OwnershipCall
    {
        OwnershipNotify notify;
        LivingWorldBuilding *building;
        Int newOwnerID;
        void operator()(LivingWorldBuildingObserver *observer) const;
    };

    void apply(const Call &call);
    void apply(const OwnershipCall &call);
    void forEach(Notify notify, LivingWorldBuilding *building);
    void forEach(OwnershipNotify notify, LivingWorldBuilding *building, Int newOwnerID);

private:
    _STL::vector<LivingWorldBuildingObserver *> m_observers;
    UnsignedInt m_index;
};

typedef char LivingWorldBuildingObserverListSize[(sizeof(LivingWorldBuildingObserverList) == 16) ? 1 : -1];
typedef char LivingWorldBuildingNotifySize[(sizeof(LivingWorldBuildingObserverList::Notify) == 16) ? 1 : -1];

class LivingWorldBuildingObserver
{
public:
    virtual void onConstructionComplete(LivingWorldBuilding *building);
    virtual void onBuildingDeleted(LivingWorldBuilding *building);
    virtual void onBuildingDestroyed(LivingWorldBuilding *building);
    virtual void onBuildingChangingOwner(LivingWorldBuilding *building, Int newOwnerID);
};

// 0x004E119C stores the Snapshot table 0x00861618 at +0 and the
// turn-observer table 0x00861610 at +4. Both base tables are restored
// by 0x004E0D67 in reverse construction order.
class LivingWorldBuilding : public Snapshot, public LivingWorldTurnObserver
{
public:
    LivingWorldBuilding(LivingWorldRegion *region, const Coord2D &position,
        const LivingWorldBuildingTemplate *buildingTemplate, Int id);
    virtual ~LivingWorldBuilding();

    virtual void BeginTurn(Int turn, Int phase);
    LivingWorldPlayer *getOwningPlayer();
    Bool shouldCreateGhostObject(Bool checkTurn);
    Bool onDestroyed();
    void createIcon();
    void rva004E0CA3();
    void rva004E0D19(Int newOwnerID);
    void createGhostObject();
    UnsignedByte get() const;
    void rva004E0845();
    Int getID() const { return m_unk0x18; }
    const LivingWorldBuildingTemplate *getBuildingTemplate() const { return m_buildingTemplate; }
    LivingWorldRegion *getRegion() const { return m_region; }
    // Zero while +0x20 is still -1, otherwise the cached nugget results.
    Int getNuggetSlot8Value() const;
    UpgradeTroopsCounter *getNuggetSlot10Value() const;
    virtual const char *GetSnapshotName() const;

protected:
    virtual void loadPostProcess() {} // native 0x000B3FD0
    virtual void xfer(Xfer *xfer); // native 0x004E0E78

private:
    void notifyObservers(LivingWorldBuildingObserverList::Notify notify, LivingWorldBuilding *building);
    void notifyObservers(LivingWorldBuildingObserverList::OwnershipNotify notify, LivingWorldBuilding *building, Int newOwnerID);

    LivingWorldBuildingObserverList m_unk0x08; // 0x00330757 constructs the list at +8
    Int m_unk0x18; // fourth constructor argument
    Int m_unk0x1C; // signed integer saved at 0x004E0EB3
    Int m_unk0x20; // signed integer saved at 0x004E0EF1 for version >=5
    LivingWorldRegion *m_region; // first constructor argument
    const LivingWorldBuildingTemplate *m_buildingTemplate; // third constructor argument
    Rva0052B278 *m_icon; // createIcon constructs this at 0x004E067E
    _STL::vector<BuildingNuggetView *> m_nuggets; // 0x002E00F9 clones the template nuggets
    AptRef<ArmySummaryEntry> m_armySummaryEntry; // set by 0x004E0BDC and released via +0xAC
    Int m_nuggetSlot8Value; // last non-zero nugget slot 8 result, cached at 0x004E0809
    UpgradeTroopsCounter *m_nuggetSlot10Value; // last non-zero nugget slot 10 result, cached at 0x004E0809
    Coord2D m_position; // constructor copies the second argument, xfer slot 20 transfers it
    Bool m_unk0x50;
    Bool m_unk0x51;
};
