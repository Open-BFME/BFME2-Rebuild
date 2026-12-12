// The module that chooses when the AI uses a configured special power.
#pragma once
#ifndef BFME2_A_I_SPECIAL_POWER_UPDATE_H
#define BFME2_A_I_SPECIAL_POWER_UPDATE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/Coord3D.h"
#include "GameLogic/Module/UpdateModule.h"

class Thing;
class ModuleData;
class Xfer;
class AISpecialPower;

// UpdateModule ends at 0x20; this class's members follow it.
typedef char AISpecialPowerUpdate_base_size[(sizeof(UpdateModule) == 0x20) ? 1 : -1];

class AISpecialPowerUpdate : public UpdateModule
{
public:
	AISpecialPowerUpdate(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual UpdateSleepTime update();		// UpdateModuleInterface slot 0 (pure in UpdateModule)
	const char *name() const;   // (non-virtual literal name getter, QBE)
	virtual const char *GetSnapshotName() const;
	virtual ~AISpecialPowerUpdate();
	virtual void mapLoadPostProcess(const Dict *properties);
	virtual Bool vslot13() const { return false; }	// primary slot 13, new in this class; retail folds it into the shared return-false body

protected:
	virtual void xfer(Xfer *xfer);

public:
	Bool m_unk0x20;                                // +0x20; xfer Bool
	Bool m_unk0x21;                                // +0x21; xfer Bool
	AISpecialPower *m_specialPower;                // +0x24; deleted by the destructor
protected:
	virtual void loadPostProcess() { UpdateModule::loadPostProcess(); }	// retail slot 1 0x00497805: a jmp to UpdateModule's

private:
	void postInitAISpecialPower();
};
// SIZE 0x28
typedef char AISpecialPowerUpdate_size[(sizeof(AISpecialPowerUpdate) == 0x28) ? 1 : -1];
typedef char AISpecialPowerUpdate_off_m_unk0x20[(offsetof(AISpecialPowerUpdate, m_unk0x20) == 0x20) ? 1 : -1];
typedef char AISpecialPowerUpdate_off_m_unk0x21[(offsetof(AISpecialPowerUpdate, m_unk0x21) == 0x21) ? 1 : -1];
typedef char AISpecialPowerUpdate_off_m_unk0x24[(offsetof(AISpecialPowerUpdate, m_specialPower) == 0x24) ? 1 : -1];

// Placeholder owners of two AI special power helpers; their real class names
// are still unknown. Layouts cover only the members these helpers touch.
struct Rva005D9D81Pos
{
	char m_unknown[56];
	Coord3D m_pos;

	const Coord3D *getPosition() const { return &m_pos; }
};

class Rva005D9D81
{
public:
	bool rva005D9D81(const Rva005D9D81Pos *a, const Rva005D9D81Pos *b);
};

class Rva005D9E02
{
public:
	void rva005D9E02();

private:
	char m_unknown[32];
	unsigned int m_flagsA;
	unsigned int m_flagsB;
	unsigned int m_flagsC;
	unsigned int m_flagsD;
	unsigned int m_flagsE;
	unsigned int m_flagsF;
};

#endif
