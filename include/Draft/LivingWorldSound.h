// DRAFT: Sound state and assignment layout verified against retail.
#pragma once
#ifndef BFME2_LIVING_WORLD_SOUND_H
#define BFME2_LIVING_WORLD_SOUND_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/Coord3D.h"
#include "Common/Region2D.h"
#include "Common/AsciiString.h"
#include "Common/OpaqueRefElement4.h"
#include "Common/BitFlags.h"
#include "Common/Snapshot.h"

class LivingWorldSound : public Snapshot
{
protected:

	virtual const char *GetSnapshotName() const;			// slot 2; retail vtable 0x00837A08

public:

	LivingWorldSound &operator=(const LivingWorldSound &that);
	void stop();
	void play();

	AsciiString m_name;
	Coord3D m_position;
	OpaqueRefElement4 m_sound;
	BitFlags<7> m_flags;
	Region2D m_zoomRegion;
	UnsignedInt m_playingHandle;
	Bool m_startedPlaying;
	Bool m_wasVisible;
	Bool m_wasZoomedIn;
};
typedef char LivingWorldSound_off_m_name[(offsetof(LivingWorldSound, m_name) == 0x4) ? 1 : -1];
typedef char LivingWorldSound_off_m_position[(offsetof(LivingWorldSound, m_position) == 0x8) ? 1 : -1];
typedef char LivingWorldSound_off_m_sound[(offsetof(LivingWorldSound, m_sound) == 0x14) ? 1 : -1];
typedef char LivingWorldSound_off_m_flags[(offsetof(LivingWorldSound, m_flags) == 0x18) ? 1 : -1];
typedef char LivingWorldSound_off_m_zoomRegion[(offsetof(LivingWorldSound, m_zoomRegion) == 0x1C) ? 1 : -1];

typedef char LivingWorldSound_off_m_playingHandle[(offsetof(LivingWorldSound, m_playingHandle) == 0x2C) ? 1 : -1];
typedef char LivingWorldSound_off_m_startedPlaying[(offsetof(LivingWorldSound, m_startedPlaying) == 0x30) ? 1 : -1];
typedef char LivingWorldSound_off_m_wasVisible[(offsetof(LivingWorldSound, m_wasVisible) == 0x31) ? 1 : -1];
typedef char LivingWorldSound_off_m_wasZoomedIn[(offsetof(LivingWorldSound, m_wasZoomedIn) == 0x32) ? 1 : -1];

#endif
