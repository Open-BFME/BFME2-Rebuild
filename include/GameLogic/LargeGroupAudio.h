// LargeGroupAudio: the subsystem that plays crowd sounds for large unit groups.
// SIZE 0x40. SubsystemInterface (+0x00) and Snapshot (+0x0C) are the bases; the
// constructor builds three vectors, allocates the 0x1C-byte object at +0x34 and
// starts with the refresh latch clear and the map list marked stale.
// Only the members read by the implemented functions are named; the two vectors
// at +0x1C and +0x28 are padded until their element types are recovered.
#pragma once
#ifndef BFME2_LARGE_GROUP_AUDIO_H
#define BFME2_LARGE_GROUP_AUDIO_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class LargeGroupAudioAudioMap;
class INI;
class Overridable;

class LargeGroupAudio : public SubsystemInterface, public Snapshot
{
public:
	UnsignedByte rva0020DA21(INI *ini);
	Overridable *removeOverrides();							// 0x0020DEB0
	virtual void init();									// slot 1
	virtual Bool attemptRefresh();							// slot 5: reports the INI refresh latch once
	virtual void reset();									// slot 9
	virtual void update();									// slot 10

protected:
	virtual const char *GetSnapshotName() const;			// Snapshot slot 2

public:
	std::vector<LargeGroupAudioAudioMap *> m_audioMaps;		// +0x10 LargeGroupAudioMap blocks
	char m_pad1C[0x18];										// +0x1C two further vectors, element types unknown
	char m_pad34[4];										// +0x34 owned object, 0x1C bytes
	Bool m_dirty;											// +0x38 set after init and reset, cleared by update
	Bool m_refreshRequested;								// +0x39 latch consumed by attemptRefresh
	Bool m_pad3A;											// +0x3A
	char m_pad3C[4];										// +0x3C
};
// SIZE 0x40
typedef char LargeGroupAudioSize[(sizeof(LargeGroupAudio) == 0x40) ? 1 : -1];
typedef char LargeGroupAudioMapsOffset[(offsetof(LargeGroupAudio, m_audioMaps) == 0x10) ? 1 : -1];
typedef char LargeGroupAudioRefreshOffset[(offsetof(LargeGroupAudio, m_refreshRequested) == 0x39) ? 1 : -1];

#endif
