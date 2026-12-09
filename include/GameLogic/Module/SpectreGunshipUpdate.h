// SpectreGunshipUpdate.h: the Spectre gunship special-power update module (Zero Hour's SpectreGunshipUpdate).
// Target facts (retail game.dat 1.06): setLogicalStatus stores its argument at +0x64, which is the gunship status;
// the members between the SpecialPowerUpdateModule base (SIZE 0x38) and +0x64 are not established.
#pragma once
#ifndef BFME2_SPECTRE_GUNSHIP_UPDATE_H
#define BFME2_SPECTRE_GUNSHIP_UPDATE_H

#include "Common/GameType.h"
#include "GameLogic/Module/SpecialPowerUpdateModule.h"

enum GunshipStatus
{
	GUNSHIP_STATUS_INSERTING,
	GUNSHIP_STATUS_ORBITING,
	GUNSHIP_STATUS_DEPARTING,
	GUNSHIP_STATUS_IDLE
};

class SpectreGunshipUpdate : public SpecialPowerUpdateModule
{
protected:
	void setLogicalStatus(GunshipStatus newStatus);

	UnsignedInt m_unk0x38[11];	// +0x38..+0x64
	GunshipStatus m_status;		// +0x64
};

#endif
