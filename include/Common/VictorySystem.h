// VictorySystem.h: faction victory grids. SIZE 0x140.
// Target: ctor4054E1 calls SubsystemInterface at +0, constructs Snapshot at
// +0xC, then stores tables C388D4 (15 slots) and C388C4 (4 slots). GameEngine
// allocates 0x140 before that constructor. newMap404DE5 is primary slot14.
// Constructor/destructor, init4055F2 and update405315 establish these fields;
// member spellings below describe roles, not recovered original identifiers.
// Snapshot's xfer slot is the map's DoXfer4056ED; the C++ spelling differs.
#pragma once
#ifndef BFME2_VICTORYSYSTEM_H
#define BFME2_VICTORYSYSTEM_H
#include <stddef.h>
#include "Common/SubsystemInterface.h"
#include "Common/Snapshot.h"
#include "Common/AsciiString.h"
#include <vector>
class AsciiString;
class CellGrid;
class Xfer;

// One cell of a victory grid, 0xA8 bytes: two runs of twenty reals followed by two words.
struct CellGridCell
{
    void clear();
    void decay(Real scale, Real subtract);
    void xfer(Xfer *xfer);
	Real m_first[20];	// 0x00
	Real m_second[20];	// 0x50
	UnsignedInt m_firstCount;	// 0xA0
	UnsignedInt m_secondCount;	// 0xA4
};
// One faction's victory tuning: its name and five reals (the INI block's fields).
class FactionVictoryParameters
{
public:
    FactionVictoryParameters() : m_allyDeathScaleFactor(0.0f), m_enemyKillScaleFactor(0.0f),
        m_mapToCellVictoryRatio(0.0f), m_victoryThreshold(0.0f), m_majorUnitValue(0.0f) {}
    void xfer(Xfer *xfer);
    AsciiString m_name; //0
    float m_allyDeathScaleFactor, m_enemyKillScaleFactor, m_mapToCellVictoryRatio; //4..C
    float m_victoryThreshold, m_majorUnitValue; //10..14
};
class VictorySystem : public SubsystemInterface, public Snapshot
{
public:
    VictorySystem();
    virtual ~VictorySystem();
    virtual void init();
    virtual void reset();
    virtual void update();
    virtual void loadPostProcess() {}
    virtual const char *GetSnapshotName() const;
    virtual void xfer(Xfer *);
    virtual void newMap(); // primary slot14, +0x38
    FactionVictoryParameters *findFactionVictoryParameters(const AsciiString &name);
    void rva00404A29(); // 0x00404A29, update's last step
    void rva00405094(); // 0x00405094, update's first step
    void rva00405258(); // 0x00405258, update's second step

    float m_cellSize; //10
    unsigned int m_playerCount; //14
    float m_firstScale, m_secondScale, m_unk0x20, m_unk0x24; //18..24
    int m_playerParameterIndex[20]; //28
    CellGridCell m_rootCell; //78
    _STL::vector<FactionVictoryParameters> m_factionVictoryParameters; //120
    CellGrid *m_grids[2]; //12C
    bool m_initialized; //134
    unsigned int m_activeGrid; //138
    int m_currentPlayer; //13C
};
typedef char VictorySystemSize[sizeof(VictorySystem)==0x140?1:-1];
typedef char VictorySystemCellSizeOffset[offsetof(VictorySystem,m_cellSize)==0x10?1:-1];
typedef char VictorySystemInitializedOffset[offsetof(VictorySystem,m_initialized)==0x134?1:-1];
#endif
