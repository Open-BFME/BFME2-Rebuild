#pragma once

#include <utility>
#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"
#include "GameClient/InGameHelpBox.h"

namespace StrategicHUD
{
// The campaign map's stats panel, as the HUD sees it: command points, three
// bonuses, the resource multiplier and power points. Its own table is eight
// pure-call slots, which the implementation's destructor restores.
class StatsDisplay
{
public:
	virtual _STL::pair<int, int> GetCommandPoints() const = 0;
	virtual void SetCommandPoints(_STL::pair<int, int> points) = 0;
	virtual int GetBonus(int index) const = 0;
	virtual void SetBonus(int index, int bonus) = 0;
	virtual float GetResourceMultiplier() const = 0;
	virtual void SetResourceMultiplier(float multiplier) = 0;
	virtual int GetPowerPoints() const = 0;
	virtual void SetPowerPoints(int points) = 0;

protected:
	~StatsDisplay() {}
};

// The HUD allocates this as a 64-byte object when the stats movie loads,
// passing the movie level and the panel's clip name. Each stat is shown on
// its own text row: command points on row 0, the bonuses on rows 1 to 3,
// the resource multiplier on row 4 and power points on row 5.
class StatsDisplayImpl : public StatsDisplay
{
public:
	StatsDisplayImpl(int level, const AsciiString &name);
	~StatsDisplayImpl();

	virtual _STL::pair<int, int> GetCommandPoints() const;
	virtual void SetCommandPoints(_STL::pair<int, int> points);
	virtual int GetBonus(int index) const;
	virtual void SetBonus(int index, int bonus);
	virtual float GetResourceMultiplier() const;
	virtual void SetResourceMultiplier(float multiplier);
	virtual int GetPowerPoints() const;
	virtual void SetPowerPoints(int points);

	void SetHelpBox(InGameHelpBox *helpBox);
	void SetRowText(int row, const UnicodeString &text);
	void OnStatRollOver(const char *path);
	void OnStatRollOut(const char *path);

private:
	int m_level;                             // +0x04
	AsciiString m_name;                      // +0x08
	AptCommandMapAdder m_commands;           // +0x0C
	InGameHelpBox *m_helpBox;                // +0x18
	AptRef<InGameSimpleHelp> m_helpText;     // +0x1C, shown in the help box for the rolled-over row
	int m_rolledOverRow;                     // +0x20, starts at -1
	_STL::pair<int, int> m_commandPoints;    // +0x24, current and maximum
	int m_bonuses[3];                        // +0x2C
	float m_resourceMultiplier;              // +0x38, starts at 1
	int m_powerPoints;                       // +0x3C
};

typedef char StatsDisplayImpl_size[(sizeof(StatsDisplayImpl) == 0x40) ? 1 : -1];
}
