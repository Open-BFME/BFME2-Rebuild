// LivingWorldSound.h: a named ambient world sound, kept as a Snapshot.
//
// Target facts:
// - Single inheritance from Snapshot; the virtual table carries the four
//   Snapshot slots: slot 0 is this class's scalar deleting destructor
//   (destroys the sound reference and the name, then restores Snapshot's
//   table), slot 1 loadPostProcess has an empty body (bare return),
//   slot 2 GetSnapshotName returns "LivingWorldSound", and slot 3 xfer
//   stops playback when loading and serializes the playing handle and
//   the playback state flags.
// - The name constructor builds the name, zeroes the position, nulls the
//   sound reference, zeroes the flags, seeds the zoom region from the
//   world-wide defaults, and sets the playing handle to the idle
//   sentinel with the playback state flags clear. The copy constructor
//   copies every member except the playing handle, which it likewise
//   resets to the idle sentinel, then starts playback when the source
//   handle shows a playing sound and a sound reference is present.
// - m_sound is the reference-counted audio event: copying it takes a
//   reference and destroying or assigning it releases the old event.
//   AudioEventRTS is constructed from it together with the position.
// - m_flags is the seven-name flag set the INI parser reads for this
//   class (ZOOMED_IN, ZOOMED_OUT, ZOOMING_IN, VISIBLE, ONCE, NO_KILL,
//   FADE_IN): the three zoom bits are mutually exclusive, and play()
//   tests the FADE_IN bit.
#pragma once
#ifndef BFME2_LIVING_WORLD_SOUND_H
#define BFME2_LIVING_WORLD_SOUND_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/BitFlags.h"
#include "Common/Coord3D.h"
#include "Common/OpaqueRefElement4.h"
#include "Common/Region2D.h"
#include "Common/Snapshot.h"

class LivingWorldSound : public Snapshot
{
public:
	LivingWorldSound(const AsciiString &name);
	LivingWorldSound(const LivingWorldSound &that);
	virtual ~LivingWorldSound();	// slot 0: scalar deleting destructor for this class

	LivingWorldSound &operator=(const LivingWorldSound &that);
	void stop();
	void play();

protected:
	virtual void loadPostProcess() {}	// slot 1: empty body (bare return)
	virtual const char *GetSnapshotName() const;	// slot 2: returns the snapshot name
	virtual void xfer(Xfer *xfer);	// slot 3: serializes the playback state

public:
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
typedef char LivingWorldSoundSize[(sizeof(LivingWorldSound) == 0x34) ? 1 : -1];

#endif
