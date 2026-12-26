#pragma once

#include "Common/Coord3D.h"
#include "Common/GameType.h"
#include "Common/Vector.h"

class AITactic;
class AITacticsGenerator;
class AITarget;
class AITargetChooser;
class Object;
class Player;
class Rva00506A52;
class Team;
class Xfer;

// A circle on the map the tactical AI keeps track of. The type name is the one the ledger gives its constructor.
struct Rva002C5EF0
{
    UnsignedInt m_id;       // +0x00 a running number, or that of the zone it replaces
    Coord3D m_position;     // +0x04
    UnsignedInt m_unk0x10;  // AIStructureCreepTactic only picks a zone while this is below two
    Real m_radius;          // +0x14
    Real m_unk0x18;         // sums a template value over the enemy attackers and heroes in the circle
    UnsignedInt m_frame;    // +0x1C the logic frame the record was made
};
typedef char InterestZoneSizeCheck[(sizeof(Rva002C5EF0) == 0x20) ? 1 : -1];

// The base constructor at 0x00506B1B builds the three-slot table 0x00C63F9C.
class Rva00506B1B
{
public:
    Rva00506B1B();
    virtual ~Rva00506B1B();
    virtual void rva002C6779() = 0;
    virtual void rva002C61AF() = 0;

protected:
    bool m_unk0x04; // set false by the base constructor
};

// Constructor 0x002C60E4 calls 0x00506B1B and stores the table 0x00C004E4.
class TacticalAI : public Rva00506B1B
{
public:
    TacticalAI(Player *player, bool createChooser);
    virtual ~TacticalAI();
    virtual void rva002C6779();
    virtual void rva002C61AF();

    void Register(Team *team);
    void UnRegister(Team *team);
    void DoXfer(Xfer *xfer);
    void updateInterestZones();
    bool checkEnemyForAttackMove(Object *object, Object *enemy);
    const _STL::vector<Rva002C5EF0 *> &getInterestZones() const { return m_interestZones; }

private:
    Player *m_player; // 0x002C6779 passes it to the generator when activating a tactic
    AITargetChooser *m_targetChooser; // constructor 0x0050542B at 0x002C6144
    AITacticsGenerator *m_tacticsGenerator; // 0x002C5FAA, 0x002C5FB2 and 0x002C63F6
    AITarget *m_selectedTarget; // 0x002C6779 stores the result of getBestTarget (0x005053A4)
    AITarget *m_unk0x18; // 0x002C6779 uses this target if no chooser is present
    Rva00506A52 *m_unk0x1C; // allocated at 0x002C617C, updated through 0x00506AFA
    _STL::vector<Rva002C5EF0 *> m_interestZones; // 0x002C63A1 saves and restores these records
};
