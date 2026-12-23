// LivingWorldBuildingNuggetIncreaseCommandPoints.h: the living-world building nugget that raises the
// owner's command points while its building stands.
// Target facts: the nugget shares the primary nugget base (building +0x04, template +0x08) and adds
// a byte at +0x0C recording whether the bonus has been applied.
#pragma once
#ifndef BFME2_LIVINGWORLDBUILDINGNUGGETINCREASECOMMANDPOINTS_H
#define BFME2_LIVINGWORLDBUILDINGNUGGETINCREASECOMMANDPOINTS_H

#include "GameLogic/LivingWorldBuildingNuggetUpgradeTroops.h"

class LivingWorldBuildingNuggetIncreaseCommandPoints : public Rva004CE6E4
{
public:
	void adjustCommandPoints(Int delta);
	void activate();

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

public:
	Bool m_activated;	// +0x0C
};

#endif
