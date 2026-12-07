// Strategic HUD region stats tray: build plots, armory points and command
// points, each shown as "count/max" and each with its own roll-over clip.
#pragma once

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class RegionStatsTrayMovieClip
{
public:
	class Impl;
	class Stat;
	class StatListener;

	RegionStatsTrayMovieClip(int level, const AsciiString &name);
	~RegionStatsTrayMovieClip();

	Stat *GetBuildPlotsStat();
	Stat *GetArmoryPointsStat();
	Stat *GetCommandPointsStat();
	bool IsVisible() const;

	void SetBuildPlots(int count, int max);
	void SetArmoryPoints(int count, int max);
	void SetCommandPoints(int count, int max);
	void SetVisibility(bool visible);

private:
	Impl *m_impl;	// +0x00, owned
};

// One stat's roll-over clip. It reports roll-over and roll-out to its
// listener, and tells the listener when it is destroyed.
class RegionStatsTrayMovieClip::Stat
{
public:
	Stat(int level, const AsciiString &name, const char *stat);
	virtual ~Stat();

	StatListener *m_listener;		// +0x04
	bool m_rolledOver;				// +0x08
	AptCommandMapAdder m_commands;	// +0x0C
};

class RegionStatsTrayMovieClip::Impl
{
public:
	Impl(int level, const AsciiString &name);
	~Impl();

	void SetBuildPlots(int count, int max);
	void SetArmoryPoints(int count, int max);
	void SetCommandPoints(int count, int max);
	void SetVisibility(bool visible);

	int m_level;					// +0x00
	AsciiString m_name;				// +0x04
	int m_buildPlots;				// +0x08
	int m_maxBuildPlots;			// +0x0C
	int m_armoryPoints;				// +0x10
	int m_maxArmoryPoints;			// +0x14
	int m_commandPoints;			// +0x18
	int m_maxCommandPoints;			// +0x1C
	Stat m_buildPlotsStat;			// +0x20
	Stat m_armoryPointsStat;		// +0x38
	Stat m_commandPointsStat;		// +0x50
	bool m_visible;					// +0x68
};

// Sets the text field "<name>_<field>" of the movie at LEVEL.
void SetString(unsigned int level, const AsciiString &name, const char *field, const UnicodeString &text);

typedef char RegionStatsTrayMovieClip_size[(sizeof(RegionStatsTrayMovieClip) == 4) ? 1 : -1];
typedef char RegionStatsTrayMovieClip_Stat_size[(sizeof(RegionStatsTrayMovieClip::Stat) == 0x18) ? 1 : -1];
typedef char RegionStatsTrayMovieClip_Impl_size[(sizeof(RegionStatsTrayMovieClip::Impl) == 0x6C) ? 1 : -1];
}
