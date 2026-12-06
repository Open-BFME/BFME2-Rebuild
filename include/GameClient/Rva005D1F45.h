// A click handler of the War of the Ring strategic UI that turns a right-click
// on the map into an army move request. The class name is the ledger's; the
// table pointer at +0 is not recovered.
#pragma once
#ifndef BFME2_RVA005D1F45_H
#define BFME2_RVA005D1F45_H

class GameMessage;
class LivingWorld;
class LivingWorldArmy;
class LivingWorldBuildPlot;
struct IRegion2D;

class Rva005D1F45
{
public:
	int rva005D1F45(IRegion2D *region, int unused);
	int rva005D1FD3(GameMessage *msg);

private:
	unsigned char m_unk0x00[0x04];
	LivingWorld *m_view;					// +0x04
	LivingWorldBuildPlot *m_plot;				// +0x08
	LivingWorldArmy *m_army;				// +0x0C
};

#endif
