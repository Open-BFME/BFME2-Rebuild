// ExperienceTracker.h: an object's experience and current level. SIZE 0x34.
//
// Target facts: the constructor 0x0039AEBC (ExperienceTracker(const ThingTemplate *))
// stores the Snapshot-derived table 0x00C1AD20, the template at +0x04, zeroes
// +0x08..+0x14 and +0x24..+0x30, sets +0x18 = -1, +0x1C = 1.0f and the byte
// +0x20, keys the template's name string (+0x64) into +0x30 through
// NameKeyGenerator::nameToKey, and allocates a 0x14-byte helper (constructor
// 0x0039AE30, given this) into +0x2C. xfer 0x0039AFC8 (version 5) transfers
// +0x10 as a Real (an Int before version 2), the AsciiString +0x08 (re-keyed
// into +0x0C on load), the Real +0x1C, the Int +0x14, a dropped Int before
// version 4, the Int +0x24, the Bool +0x20, the Int +0x18, the helper through
// its slot 2 (version 2+), the name key +0x30 (version 3+) and the Int +0x28
// (version 5+). loadPostProcess 0x0039AC9C forwards to the helper's slot 1.
// isTrainable 0x0039ADAF reads the template's IsTrainable (+0x5E7).
// The levels themselves live in TheExperienceLevelStore (0x00DFECC4), which
// FindCurrentLevel / FindExperienceLevelList are given this tracker.
// Retail's table has __purecall in slot 2 (GetSnapshotName) and in slot 4, so
// the class is abstract. Object's constructor 0x00299AC5 creates the derived
// ExperienceTrackerObject (0x40 bytes) for Object +0x264; its table is
// 0x00C1AD34 and its slot 2 returns "ExperienceTrackerObject". The ledger
// names most of that class's members after ExperienceTracker, and they are
// declared here under those names.
// Donor facts: Zero Hour's ExperienceTracker names m_currentExperience and
// m_experienceScalar (1.0 by default) and isTrainable.
#pragma once
#ifndef BFME2_EXPERIENCETRACKER_H
#define BFME2_EXPERIENCETRACKER_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/Snapshot.h"
#include "GameLogic/ExperienceLevelStore.h"

class ExperienceLevel;
class ExperienceScalarTable;
class ExperienceTracker;
class Object;
class ThingTemplate;
class Xfer;

// The object at ExperienceTracker +0x2C: scales experience by the rank the
// tracker has above a base rank. SIZE 0x14. Real name unknown. Its own table
// (0x00C1AD60) has three slots, so it is not a Snapshot. The constructor
// 0x0039AE30 finds the scalar table the template names (+0x9C).
class ExperienceTrackerScalar
{
public:
	ExperienceTrackerScalar(const ExperienceTracker *tracker);			// 0x0039AE30
	virtual ~ExperienceTrackerScalar() {}								// slot 0, 0x0039AE75
	virtual void loadPostProcess() {}									// slot 1 (folded empty body)
protected:
	virtual void xfer(Xfer *xfer);										// slot 2, 0x0039AD0B
	friend class ExperienceTracker;
private:
	Int indexFor(Int rank) const;										// 0x0039AE92
public:
	Real getScalarForRank(Int rank) const;								// 0x0039B145 the scalar for the rank (1.0 without scalars)
	void setBaseRank(Int rank);											// 0x0039B1E2 (the ledger names it bfmeUpdate on ExperienceTracker; retail passes the +0x2C object)
	void updateScalarFromRank();										// 0x0039B1F9 updates the scalar from the tracker's rank

	const ExperienceTracker *m_tracker;									// 0x04
	Real m_scalar;														// 0x08
	Int m_baseRank;														// 0x0C
	const ExperienceScalarTable *m_scalarTable;							// 0x10
};
// SIZE 0x14

class ExperienceTracker : public Snapshot
{
public:
	ExperienceTracker(const ThingTemplate *thingTemplate);				// 0x0039AEBC
	virtual ~ExperienceTracker();

	// Rows whose map names are address placeholders.
	Int gainLevelsForExperience(Bool showEffects);						// 0x0039AC23 gains every level the experience reaches and returns the rank
	void copyExperienceFrom(const Object *object);						// 0x0039ACA4 copies that object's scalar and experience
	void setExperienceSink(ObjectID sink);
	Int getExperienceAward(const Object *killer, Bool ignoreRelationship) const;	// 0x0039ACBD the award; none for an ally unless ignored
	Int getOwnGuysDieAward(const Object *killer) const;					// 0x0039ACE3 the own-guys award, 0 when unset (-1) or for an ally
	Real getUnscaledExperience(Real amount) const;						// 0x0039ADEC returns its argument
	void setCurrentLevelName(const AsciiString &levelName);				// 0x0039AF76 sets the current level's name and key
	Real scaleByRankScalar(Real amount);								// 0x0039AF9B scales by the helper, except for structures
	void addExperience(Real amount, Bool useRankScalar, Bool useScalar, Bool showEffects, Bool unused, Real multiplier);	// 0x0039B16F
	void setRank(Int rank);												// 0x0039B20C sets the rank
	void setScalarBaseRank(Int rank);									// 0x0039B227 sets the helper's base rank
	void resetScalarBaseRank();											// 0x0039B246 the same with the current rank
	void grantLevel(const ExperienceLevel *level, Bool showEffects, Bool updateBaseRank);	// 0x0039B24F grants the level
	void grantNextLevel(Bool showEffects);								// 0x0039B28F grants the next level
	void takeLevelProperties(const ExperienceLevel &level);				// 0x0039B2E6 takes the level's name, awards and rank
	void grantLevelsUpTo(const AsciiString &levelName, Bool updateBaseRank);	// 0x0039B438 grants levels up to the named one
	void grantNamedLevel(const AsciiString &levelName, Bool updateBaseRank);	// 0x0039B4B8 grants the named level

	Bool rva0039ABFF() const;											// 0x0039ABFF (placeholder-owned row in ExperienceTracker.cpp; VeterancyCrateCollide::isValidToExecute 0x004BCEF0 calls it)
	Bool rva0039B4EC(Int levels, Bool a, Bool b);						// 0x0039B4EC (placeholder-owned row in ExperienceTracker.cpp; the crate collides call it to grant levels)
	Bool isBelowLevelRequirement() const;
	ExperienceLevelHandle getCurrentLevelHandle() const;
	Real getExperienceShortfall(Real limit, Int level) const;
	Bool isTrainable() const;											// 0x0039ADAF
	Bool rva0039AE04() const;										// 0x0039AE04 (map: ?rva0039AE04@Rva0039ADF3@@QBE_NXZ; the object at +0x34 is in the right state and the tracker is trainable: SupplyCenterDockUpdate::action 0x004A0EAD and 8 more callers)
	void rva0039B315(Real amount, Bool a, Bool b, Bool c, Bool d);	// 0x0039B315 (map: ?rva0039B315@ExperienceTracker@@QAEXM_N000@Z; grants experience)
	void rva0039B3D1(Real amount, Bool flag);	// the map's placeholder name: grants experience, following the +0x38 owner chain first; the horde's experience visitor calls it
	void rva0039B2C7(Int levels, Bool flag);	// the map's placeholder name: HordeContain gives a new banner carrier the horde's level difference through it
	void reset();												// 0x0039B548 (placeholder-owned row in ExperienceTracker.cpp; ActiveBody 0x004BDA67 calls it): clears the level, the experience and the scalar
	void resetCurrentLevel();											// 0x0039AD45 (descriptive; the map holds a placeholder): clears +0x08 and +0x0C

protected:
	virtual void loadPostProcess();										// 0x0039AC9C
	virtual const char *GetSnapshotName() const = 0;
	virtual void xfer(Xfer *xfer);										// 0x0039AFC8

public:
	// Slot 4 (role name): takes the level's name and rank; ExperienceTrackerObject also starts its effects.
	virtual void applyLevel(const ExperienceLevel *level, Bool showEffects) = 0;

	const ThingTemplate *m_thingTemplate;								// 0x04
	AsciiString m_currentLevelName;										// 0x08
	NameKeyType m_currentLevelKey;										// 0x0C
	Real m_currentExperience;											// 0x10
	Int m_unk0x14;														// 0x14
	Int m_unk0x18;														// 0x18 = -1
	Real m_experienceScalar;											// 0x1C = 1.0
	Bool m_unk0x20;														// 0x20
	Int m_unk0x24;														// 0x24
	Int m_unk0x28;														// 0x28
	ExperienceTrackerScalar *m_helper;									// 0x2C
	NameKeyType m_templateNameKey;										// 0x30
};
// SIZE 0x34

typedef char ExperienceTracker_off_m_currentExperience[(offsetof(ExperienceTracker, m_currentExperience) == 0x10) ? 1 : -1];
typedef char ExperienceTracker_off_m_templateNameKey[(offsetof(ExperienceTracker, m_templateNameKey) == 0x30) ? 1 : -1];
typedef char ExperienceTracker_size[(sizeof(ExperienceTracker) == 0x34) ? 1 : -1];
typedef char ExperienceTrackerScalar_size[(sizeof(ExperienceTrackerScalar) == 0x14) ? 1 : -1];

// The tracker of one object. SIZE 0x40.
class ExperienceTrackerObject : public ExperienceTracker
{
public:
	ExperienceTrackerObject(Object *object);							// 0x0039B0C9
	virtual ~ExperienceTrackerObject();									// slot 0, 0x0039ADF3

protected:
	virtual const char *GetSnapshotName() const;						// slot 2, 0x0039ADFE
	virtual void xfer(Xfer *xfer);										// slot 3, 0x0039B10D

public:
	virtual void applyLevel(const ExperienceLevel *level, Bool showEffects);	// slot 4, 0x0039B57F

	Object *m_object;													// 0x34
	ObjectID m_experienceSink;											// 0x38 the object that takes this one's experience (Zero Hour's name)
	Bool m_showLevelEffects;											// 0x3C = true; 0x0039B3D1 passes it on to 0x0039AC23
};
// SIZE 0x40
typedef char ExperienceTrackerObject_size[(sizeof(ExperienceTrackerObject) == 0x40) ? 1 : -1];

#endif
