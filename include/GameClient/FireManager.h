// FireManager.h: the client-side fire subsystem ("TheFireManager"), the INI
// tunables for burning-terrain particle systems and scorch marks.
// Retail: constructor at RVA 0x0030AFC4 (vtable VA 0x00BC8318), init slot 1 at
// 0x0030ADE8 (dispatches slot 14), reset slot 9 at 0x0030AEA6, update slot 10
// is the empty fold, loadDefaults slot 14 at 0x0030AE42, getCellColor slot 15
// at 0x0009862E. The name getters are the out-of-line copies at 0x00564E0D
// (+0x0C) and 0x0000161E (+0x10).
#pragma once
#ifndef BFME2_FIREMANAGER_H
#define BFME2_FIREMANAGER_H

#include "Common/SubsystemInterface.h"
#include "Common/AsciiString.h"
#include "Common/RGBColor.h"
#include "Common/RandomValue.h"

// The client-side fire subsystem ("TheFireManager"): INI tunables for the
// burning-terrain particle systems and scorch marks.
class FireManager : public SubsystemInterface
{
public:
	FireManager();
	virtual ~FireManager();

	virtual void init();
	virtual void reset();
	virtual void update() {}

	virtual void loadDefaults();
	virtual RGBColor getCellColor(Int cellX, Int cellY);

	AsciiString getSmallParticleSystemName() const;
	AsciiString getLargeParticleSystemName() const;

protected:
	AsciiString m_smallParticleSystemName;		// +0x0C
	AsciiString m_largeParticleSystemName;		// +0x10
	RGBColor m_burningColor;					// +0x14
	RGBColor m_burntColor;						// +0x20
	Bool m_scorchesEnabled;						// +0x2C
	GameClientRandomVariable m_scorchDelay;		// +0x30
	GameClientRandomVariable m_scorchSize;		// +0x3C
	Real m_scorchChance;						// +0x48
};

// SIZE 0x4C
typedef char FireManagerSize[(sizeof(FireManager) == 0x4C) ? 1 : -1];

#endif
