// Retail constructor 0x005AB91D calls Rva005DCC24 and installs table 0x00C722EC.
#pragma once
#ifndef BFME2_AISTRUCTURECREEPTACTIC_H
#define BFME2_AISTRUCTURECREEPTACTIC_H

#include "GameLogic/SkirmishAI/AIBuildable.h"
#include "GameLogic/SkirmishAI/AITacticKinds.h"

class Object;

class AIStructureCreepTactic : public Rva005DCC24
{
public:
	AIStructureCreepTactic();
	virtual Bool canRun(void *request);			// the base pure slots the class overrides (rows not written)
	virtual void cleanUp();
	virtual void xfer(Xfer *xfer);
	virtual unsigned int vslot04(); // native 0x0008BB81
	virtual void run();
	virtual void update();
	virtual ~AIStructureCreepTactic();
	virtual AITactic *create();							// Slot 9

	Bool isOffensiveBuilding(Object *object);			// whether the object's template is one the army builds as a creep structure
	AsciiString getBuildTemplateName();					// the next creep structure name, picked at random the first time
	Bool findBestInterestZone();						// takes the newest zone where enough allied fighters stand

	ObjectID m_unk0x58; // 0x005AB843 transfers it through XferObjectID
	UnsignedInt m_unk0x5C;
	AIBuildable *m_buildRequest; // xfer load constructs this request via 0x00573A9B
	UnsignedInt m_unk0x64;
	UnsignedInt m_unk0x68;						// +0x68: create (0x005AB9AF) copies the creator's dword here after the constructor
	Int m_unk0x6C;
	Int m_unk0x70;
	Int m_unk0x74;
	Bool m_unk0x78;
	Bool m_unk0x79;
	Int m_unk0x7C;
};
// SIZE 0x80
typedef char AIStructureCreepTactic_size[(sizeof(AIStructureCreepTactic) == 0x80) ? 1 : -1];

#endif
