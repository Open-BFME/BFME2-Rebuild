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
#include "Common/BitFlags.h"
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class LargeGroupAudioAudioMap;
class LargeGroupAudioKeyMap;
class INI;

// The position pair the subject interface returns by value (the ledger spells the type by address).
struct Rva004ABA81Pair
{
	Rva004ABA81Pair(const float &xValue, const float &yValue) : x(xValue), y(yValue) {}
	float x;	// 0x0
	float y;	// 0x4
};

// What the large-group audio system reads from everything it plays crowd sounds for: a pure table of twelve slots.
class LargeGroupAudioSubject
{
public:
	virtual Rva004ABA81Pair rva004ABA81() const = 0;							// 0
	virtual Rva004ABA81Pair getPosition() const = 0;							// 1
	virtual const BitFlags<591> &getRecordedModelConditions() const = 0;		// 2
	virtual const BitFlags<591> &rva004ABAAA() const = 0;						// 3
	virtual const BitFlags<101> &getRecordedStatusBits() const = 0;				// 4
	virtual const BitFlags<101> &rva004ABAB3() const = 0;						// 5
	virtual UnsignedShort getUnitWeight() = 0;									// 6
	virtual LargeGroupAudioKeyMap *get() const = 0;								// 7
	virtual Bool rva004ABACB() = 0;												// 8
	virtual Bool getRecordedNeutralControlled() const = 0;						// 9
	virtual Int getRecordedFrame() const = 0;									// 10
	virtual ~LargeGroupAudioSubject() {}										// 11 the deleting destructor
};

class LargeGroupAudio : public SubsystemInterface, public Snapshot
{
public:
	UnsignedByte rva0020DA21(INI *ini);
	// Hand the subject to every audio map, unless the list is stale or the maps were done this frame.
	void updateSubject(LargeGroupAudioSubject *subject);
	void registerSubject(LargeGroupAudioSubject *subject);
	void rva0020D959(LargeGroupAudioSubject *subject);	// the reverse of registerSubject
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
	Int m_pad3C;											// +0x3C a logic frame: no subject is handed on during it
};
// SIZE 0x40
typedef char LargeGroupAudioSize[(sizeof(LargeGroupAudio) == 0x40) ? 1 : -1];
typedef char LargeGroupAudioMapsOffset[(offsetof(LargeGroupAudio, m_audioMaps) == 0x10) ? 1 : -1];
typedef char LargeGroupAudioRefreshOffset[(offsetof(LargeGroupAudio, m_refreshRequested) == 0x39) ? 1 : -1];

extern LargeGroupAudio *TheLargeGroupAudio;

#endif
