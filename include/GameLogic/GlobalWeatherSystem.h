// The weather subsystem owns the five parsed weather records beginning at +0x30.
// Constructor 0x00318588 installs SubsystemInterface at +0 and Snapshot at +0x0C.
// Its element constructor 0x00318329 clears the reference at +0 and the flag at +4.
// The destructor at 0x0010F149 releases the sound handle's counted pointee.
#pragma once
#ifndef BFME2_GLOBALWEATHERSYSTEM_H
#define BFME2_GLOBALWEATHERSYSTEM_H

#include "Common/AsciiString.h"
#include "Common/BitFlags.h"
#include "Common/GameAudio.h"
#include "Common/INI/FieldParse.h"
#include "Common/OpaqueRefElement4.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"
#include "GameLogic/ObjectFilter.h"

class Object;

struct WeatherData
{
	WeatherData() : m_hasLightning(false) {}

	OpaqueRefElement4 m_weatherSound;								// 0x00
	Bool m_hasLightning;								// 0x04

	static const FieldParse m_fieldParseTable[];
};

typedef char WeatherDataSize[(sizeof(WeatherData) == 8) ? 1 : -1];

class GlobalWeatherSystem : public SubsystemInterface, public Snapshot
{
public:
	GlobalWeatherSystem();
	virtual ~GlobalWeatherSystem();

	virtual void init() {}
	virtual void reset();
	virtual void update();

	static void parseWeatherData(INI *ini);

	void updateWeatherSound();
	void setWeather(Int weather, Int fireSetting, UnsignedInt duration);
	void clearWeatherEffects();
	void applyWeatherEffects(Object *obj, Bool remove);
	Int getCurrentWeather() const { return m_currentWeather; }
	unsigned char rva003182CD();					// whether the current weather has lightning

protected:
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	Int m_currentWeather;						// 0x10 GlobalWeatherType
	AudioHandle m_weatherSoundHandle;				// 0x14
	Int m_affectsType;								// 0x18 GlobalWeatherAffectsType
	ObjectFilter m_effectFilter;					// 0x1C
	AsciiString m_effectName;						// 0x20
	UnsignedInt m_unk0x24;							// 0x24
	UnsignedInt m_weatherFramesLeft;				// 0x28
	UnsignedInt m_effectFramesLeft;					// 0x2C
	WeatherData m_weather[5];						// 0x30
	BitFlags<15> m_effectCategories;				// 0x58 AttributeModifierCategoryType set
};

typedef char GlobalWeatherSystemSize[(sizeof(GlobalWeatherSystem) == 0x5C) ? 1 : -1];

extern GlobalWeatherSystem *TheGlobalWeatherSystem;

#endif /* BFME2_GLOBALWEATHERSYSTEM_H */
