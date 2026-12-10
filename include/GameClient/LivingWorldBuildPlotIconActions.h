// LivingWorldBuildPlotIconActions.h: the parts of the War of the Ring build plot icon
// that its sound and help methods read. The class names are the ledger's; their relation
// to LivingWorldBuildPlotIcon is not yet settled.
#pragma once
#ifndef BFME2_LIVINGWORLDBUILDPLOTICONACTIONS_H
#define BFME2_LIVINGWORLDBUILDPLOTICONACTIONS_H

#include "Common/Coord3D.h"
#include "Common/OpaqueRefElement4.h"

class LivingWorldRegion;

// The icon definition; the INI field table names both sounds.
struct LivingWorldBuildPlotIconTemplate
{
	unsigned char m_unk0x00[0x10];
	OpaqueRefElement4 m_onSelectedSound;			// +0x10: OnSelectedSound
	OpaqueRefElement4 m_onBuildingDestroyedSound;		// +0x14: OnBuildingDestroyedSound
};

// The build plot as the icon holds it: only the region pointer is read here.
struct Rva005E2338Elem
{
	LivingWorldRegion *getRegion() const { return m_region; }

	unsigned char m_unk0x00[0x1C];
	LivingWorldRegion *m_region;				// +0x1C
};

// The counted help handle that CreateHelpFor returns.
struct RvaF6Ret
{
	RvaF6Ret() : m_help(0) {}
	~RvaF6Ret();

	class StrategicHelp *m_help;
};

namespace StrategicInGameUI
{
	RvaF6Ret CreateHelpFor(const Rva005E2338Elem *plot);
}

// The icon's base: its slot 1 body is called directly by the override.
class Rva005391A9
{
public:
	virtual ~Rva005391A9();
	void rva005391A9();

protected:
	const LivingWorldBuildPlotIconTemplate *getTemplate() const { return m_template; }

	unsigned char m_unk0x04[0x14 - 0x04];
	LivingWorldBuildPlotIconTemplate *m_template;		// +0x14
	Coord3D m_position;					// +0x18
	unsigned char m_unk0x24[0x2C - 0x24];
};

class Rva0059E242 : public Rva005391A9
{
public:
	virtual void rva0059DF60();
	virtual void rva0059DFFB();

private:
	unsigned char m_unk0x2C[0x38 - 0x2C];
	Rva005E2338Elem *m_plot;				// +0x38
};

class Rva0059E098Class
{
public:
	RvaF6Ret rva0059E098();

private:
	unsigned char m_unk0x00[0x38];
	Rva005E2338Elem *m_plot;				// +0x38
};

#endif
