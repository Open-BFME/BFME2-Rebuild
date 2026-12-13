#pragma once
#ifndef BFME2_LIVINGWORLDBUILDPLOT_H
#define BFME2_LIVINGWORLDBUILDPLOT_H

#include "Common/Coord2D.h"
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "GameLogic/LivingWorldTurnObserver.h"

class LivingWorldBuilding;
class LivingWorldBuildingTemplate;
class LivingWorldRegion;
class Xfer;

class LivingWorldBuildPlot : public Snapshot, public LivingWorldTurnObserver
{
public:
	virtual ~LivingWorldBuildPlot();

	virtual void BeginTurn(Int turn, Int phase);

	void rva004FC176(Int arg);
	Int rva004FC207();
	void rva004FC21A();
	void ConstructBuildingImmediately(const LivingWorldBuildingTemplate *buildingTemplate);

	Bool hasCompletedBuilding() const { return m_building != NULL && !m_hidden; }
	Bool hasPendingBuilding() const { return m_hidden && m_building != NULL; }

	virtual const char *GetSnapshotName() const;

protected:
	virtual void loadPostProcess() {}
	virtual void xfer(Xfer *xfer);

public:
	UnsignedByte m_unk0x08[0x18 - 0x08];
	Int m_id;
	LivingWorldRegion *m_region;
	LivingWorldBuilding *m_building;
	Int m_unk0x24;
	Coord2D m_position;
	Int m_unk0x30;
	Bool m_hidden;
	Bool m_unk0x35;
};

typedef char LivingWorldBuildPlotSize[(sizeof(LivingWorldBuildPlot) == 0x38) ? 1 : -1];

#endif
