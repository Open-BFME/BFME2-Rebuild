// DelayedExperienceLevelGrantSystem.h: experience levels granted on the next update. SIZE 0x18.
//
// Target facts (code RVAs):
// - The constructor 0x00420E0D stores two tables: 0x0083BDC4 (14 slots, SubsystemInterface) at +0
//   and 0x0083BDB4 (4 slots, Snapshot) at +0x0C.
// - append 0x00420F0E does nothing while the +0x14 flag is set; otherwise it adds the object's ID
//   (Object +0x74), the level and the flag to the list at +0x10.
// - update 0x00420EB3 finds each entry's object, gives it the level and clears the list; reset
//   0x00420B55 clears the flag and the list.
// - GameEngine::init names the global (0x00A03144) "TheDelayedExperienceLevelGrantSystem".
#pragma once
#ifndef BFME2_DELAYEDEXPERIENCELEVELGRANTSYSTEM_H
#define BFME2_DELAYEDEXPERIENCELEVELGRANTSYSTEM_H

#include <stddef.h>
#include <list>
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class ExperienceLevel;
class Object;
class Xfer;

struct DelayedExperienceLevelGrant
{
	ObjectID m_objectID;												// 0x00
	const ExperienceLevel *m_level;										// 0x04
	Bool m_showEffects;													// 0x08
};

class DelayedExperienceLevelGrantSystem : public SubsystemInterface, public Snapshot
{
public:
	DelayedExperienceLevelGrantSystem();								// 0x00420E0D
	virtual ~DelayedExperienceLevelGrantSystem();						// 0x00420E67

	virtual void init() {}												// slot 1 (folded empty body)
	virtual void reset();												// slot 9, 0x00420B55
	virtual void update();												// slot 10, 0x00420EB3

	virtual void loadPostProcess();										// Snapshot slot 1, 0x00420B2A
	virtual const char *GetSnapshotName() const;						// Snapshot slot 2, 0x00420B2F
	virtual void xfer(Xfer *xfer);										// Snapshot slot 3, 0x00420F3F

	void append(const ExperienceLevel *level, Object *object, Bool showEffects);	// 0x00420F0E

private:
	std::list<DelayedExperienceLevelGrant> m_grants;					// 0x10
	Bool m_unk0x14;														// 0x14 append ignores grants while it is set
};
// SIZE 0x18
typedef char DelayedExperienceLevelGrantSystem_size[(sizeof(DelayedExperienceLevelGrantSystem) == 0x18) ? 1 : -1];

extern DelayedExperienceLevelGrantSystem *TheDelayedExperienceLevelGrantSystem;

#endif
