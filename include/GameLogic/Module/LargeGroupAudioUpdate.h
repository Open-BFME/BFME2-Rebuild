// LargeGroupAudioUpdate: the LargeGroupAudioUpdate update module. SIZE 0x94: UpdateModule (0x20), the
// audio control interface at +0x20 (two slots), the audio subject interface at +0x24 (eleven slots and a
// virtual destructor), the Coord2D at +0x28, the model-condition and object-status sets that xfer
// saves at +0x30 and +0x7C, the Bools at +0x8C and +0x8D and the Int at +0x90. The
// constructor runs UpdateModule's constructor and installs the tables.
#pragma once
#ifndef BFME2_LARGE_GROUP_AUDIO_UPDATE_H
#define BFME2_LARGE_GROUP_AUDIO_UPDATE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/UpdateModule.h"
#include "Common/Coord2D.h"
#include "Common/BitFlags.h"

class Thing;
class ModuleData;
class Xfer;

// UpdateModule ends at 0x20; this class's members follow it.
typedef char LargeGroupAudioUpdate_base_size[(sizeof(UpdateModule) == 0x20) ? 1 : -1];

// The position pair the subject interface returns by value (the ledger spells the type by address).
struct Rva004ABA81Pair
{
	Rva004ABA81Pair(const float &xValue, const float &yValue) : x(xValue), y(yValue) {}
	float x;	// 0x0
	float y;	// 0x4
};

// The +0x20 interface (pure table of two slots).
class LargeGroupAudioControl
{
public:
	virtual void rva004ABA71() = 0;												// 0
	virtual void rva004ABA79() = 0;												// 1
};

// The +0x24 interface the large-group audio system reads (pure table, destructor in slot 11).
class LargeGroupAudioSubject
{
public:
	virtual Rva004ABA81Pair rva004ABA81() const = 0;							// 0
	virtual Rva004ABA81Pair getPosition() const = 0;							// 1
	virtual const BitFlags<591> &getRecordedModelConditions() const = 0;		// 2
	virtual Int rva004ABAAA() const = 0;										// 3
	virtual const BitFlags<101> &getRecordedStatusBits() const = 0;				// 4
	virtual Int rva004ABAB3() const = 0;										// 5
	virtual UnsignedShort getUnitWeight() = 0;									// 6
	virtual Int get() const = 0;												// 7
	virtual Bool rva004ABACB() = 0;												// 8
	virtual Bool getRecordedNeutralControlled() const = 0;						// 9
	virtual Int getRecordedFrame() const = 0;									// 10
	virtual ~LargeGroupAudioSubject() {}										// 11
};

class LargeGroupAudioUpdate : public UpdateModule, public LargeGroupAudioControl, public LargeGroupAudioSubject
{
public:
	LargeGroupAudioUpdate(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual ~LargeGroupAudioUpdate();
	virtual void onObjectCreated();	// override: onObjectCreated slot 5 at +0x0 (0x004ABB37)
	void rva004AB90A();	// (onObjectCreated calls it unless +0x8D is set)
	virtual void onDelete();	// override: onDelete slot 8 at +0x0 (0x004ABB46)
	virtual UpdateSleepTime update();	// override: update slot 0 at +0x10 (0x004ABB4B)
	virtual DisabledMaskType getDisabledTypesToProcess() const;	// override: getDisabledTypesToProcess slot 1 at +0x10 (0x004AB9D5)

	virtual void rva004ABA71();
	virtual void rva004ABA79();

	virtual Rva004ABA81Pair rva004ABA81() const;
	virtual Rva004ABA81Pair getPosition() const;
	virtual const BitFlags<591> &getRecordedModelConditions() const;
	virtual Int rva004ABAAA() const;
	virtual const BitFlags<101> &getRecordedStatusBits() const;
	virtual Int rva004ABAB3() const;
	virtual UnsignedShort getUnitWeight();
	virtual Int get() const;
	virtual Bool rva004ABACB();
	virtual Bool getRecordedNeutralControlled() const;
	virtual Int getRecordedFrame() const;

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

public:
	Coord2D m_unk0x28;                             // +0x28; xfer Coord2D
	BitFlags<591> m_modelConditions;               // +0x30; xfer model conditions
	BitFlags<101> m_statusBits;                    // +0x7C; xfer object status
	Bool m_unk0x8C;                                // +0x8C; xfer Bool
	Bool m_unk0x8D;                                // +0x8D; xfer Bool
	Int m_unk0x90;                                 // +0x90; xfer Int
protected:
	virtual void loadPostProcess() { UpdateModule::loadPostProcess(); }	// retail slot 1 0x00497805: a jmp to UpdateModule's
};
// SIZE 0x94
typedef char LargeGroupAudioUpdate_size[(sizeof(LargeGroupAudioUpdate) == 0x94) ? 1 : -1];
typedef char LargeGroupAudioUpdate_off_m_unk0x28[(offsetof(LargeGroupAudioUpdate, m_unk0x28) == 0x28) ? 1 : -1];
typedef char LargeGroupAudioUpdate_off_m_modelConditions[(offsetof(LargeGroupAudioUpdate, m_modelConditions) == 0x30) ? 1 : -1];
typedef char LargeGroupAudioUpdate_off_m_statusBits[(offsetof(LargeGroupAudioUpdate, m_statusBits) == 0x7C) ? 1 : -1];
typedef char LargeGroupAudioUpdate_off_m_unk0x8C[(offsetof(LargeGroupAudioUpdate, m_unk0x8C) == 0x8C) ? 1 : -1];
typedef char LargeGroupAudioUpdate_off_m_unk0x8D[(offsetof(LargeGroupAudioUpdate, m_unk0x8D) == 0x8D) ? 1 : -1];
typedef char LargeGroupAudioUpdate_off_m_unk0x90[(offsetof(LargeGroupAudioUpdate, m_unk0x90) == 0x90) ? 1 : -1];

#endif
