#pragma once
#ifndef BFME2_AIFLANKATTACKTACTICIMP_H
#define BFME2_AIFLANKATTACKTACTICIMP_H

#include "Common/Coord3D.h"
#include "Common/GameType.h"
#include "Common/Vector.h"
#include "GameLogic/AITarget.h"

class Xfer;

// The map spells the target type of the path builder Rva005AA55DRecord.
struct Rva005AA55DRecord : public AITarget {};

class AIFlankAttackTacticImp
{
public:
    // Retail's new-expression for this class registers no cleanup, so the constructor cannot throw.
    AIFlankAttackTacticImp() throw();

    void DoXfer(Xfer *xfer);
    // Builds the flanking path from the start point to the goal.
    void rva005AA2D9(Rva005AA55DRecord *target, const Coord3D *start, const Coord3D *goal);

    // 0x005AA0CA consumes and increments this index as it fetches the next path point.
    UnsignedInt m_nextWaypoint;

    // 0x005AA4C1 serializes these as three-float coordinates, stepping 12 bytes at a time.
    _STL::vector<Coord3D> m_waypoints;
};

// AIFlankAttackTactic allocates 0x10 bytes for its implementation at 0x005AA280.
typedef char AIFlankAttackTacticImpSize[(sizeof(AIFlankAttackTacticImp) == 0x10) ? 1 : -1];

#endif
