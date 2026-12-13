// W3DFire.h: the game-client terrain fire subsystem and its W3D implementation.
#pragma once
#ifndef BFME2_W3DFIRE_H
#define BFME2_W3DFIRE_H

#include "Common/AsciiString.h"
#include "Common/RandomValue.h"
#include "Common/RGBColor.h"
#include "Common/SubsystemInterface.h"
#include "GameClient/ParticleSys.h"

// The game-client terrain fire subsystem: scorch and burn settings read from the
// TerrainFireSystem / TerrainSmokeSystem / BurntTerrainColor / FuelIndicatorColor /
// EnableScorches / ScorchFrequency / ScorchSize / ScorchIntensity INI block.
class TerrainFireClient : public SubsystemInterface
{
public:
	TerrainFireClient();
	virtual ~TerrainFireClient() {}

	virtual void init();
	virtual void reset();
	virtual void update() {}

	virtual void loadSettings();
	virtual RGBColor getTerrainColor(Int x, Int y);

	AsciiString getTerrainFireSystem();
	AsciiString getTerrainSmokeSystem();

protected:
	AsciiString m_terrainFireSystem;		// +0x0C
	AsciiString m_terrainSmokeSystem;		// +0x10
	RGBColor m_burntTerrainColor;			// +0x14
	RGBColor m_fuelIndicatorColor;			// +0x20
	Bool m_enableScorches;					// +0x2C
	GameClientRandomVariable m_scorchFrequency;	// +0x30
	GameClientRandomVariable m_scorchSize;		// +0x3C
	Real m_scorchIntensity;					// +0x48
};

class W3DFire : public TerrainFireClient
{
public:
	W3DFire();
	virtual ~W3DFire();

	virtual void reset();
	virtual void update();
	virtual RGBColor getTerrainColor(Int x, Int y);

	void destroyParticleSystems();
	Bool createParticleSystems();

protected:
	ParticleSystemHandle m_fireSystem;		// +0x4C
	ParticleSystemHandle m_smokeSystem;		// +0x58
	UnsignedInt m_nextScorchFrame;			// +0x64
};

#endif
