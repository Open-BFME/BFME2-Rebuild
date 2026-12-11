// War of the Ring army. Native constructor 0x0031A257 installs Snapshot at +0
// and LivingWorldTurnObserver at +4. The 0x98-byte allocation precedes the
// constructor call in 0x0031A953.
#pragma once

#include <vector>

#include "Common/Coord2D.h"
#include "Common/AsciiString.h"
#include "Common/GameAudio.h"
#include "Common/Snapshot.h"
#include "GameLogic/LivingWorldTurnObserver.h"

class ArmySummary;
class LivingWorldArmyIcon;
class LivingWorldRegion;
class LivingWorldPlayer;

class LivingWorldArmy : public Snapshot, public LivingWorldTurnObserver
{
public:
	virtual ~LivingWorldArmy();						// deleting slot 0x0031A00E
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
	virtual void BeginTurn(Int, Int);					// observer slot 0; receiver +4, 0x003191E2

	void rva00319831(Int flags);					// makes the current position the move target and notifies (LivingWorldLogic::haltArmy)
	void initiateMove(const Coord2D &position, LivingWorldRegion *region, Int flags);

	void rva00318EC0();							// Updates owner colour
	void rva0031911F(Int ownerPlayerID);					// Stores the owner, then updates colour
	bool rva00318F42();
	void stopSound();							// 0x00318BEB
	LivingWorldRegion *getRegion();						// 0x00318C32
	Int getRegionID();							// 0x00318C79
	bool isOwnedBy(const LivingWorldPlayer *player);				// 0x00318CEB
	bool isOwnedBy(Int playerID);						// 0x00318D05
	void rva00318C05(bool flag);
	void setStatusFlag(unsigned char value);
	Int getTurnsInRegion();
	LivingWorldRegion *getTrackedRegion();					// 0x00318C8D
	void setTrackedRegion(LivingWorldRegion *region);			// 0x00318BA5
	void updateRegionTracking();
	Int rva00318FBE();
	void rva00318BC6(Int value);						// forwards to the icon, then stores
	void rva003190E7(bool flag);
	void rva003192B1();
	void rva00319E7C();
	void rva00319AA0(const Coord2D *position);
	void rva00319610();
	void rva003193D1();

	unsigned char m_unk0x08[0x18 - 0x08];					// +0x08 begins with the 0x330757 listener member
	AsciiString m_heroTemplateName;
	unsigned char m_unknownBeforeID[4];
	Int m_id;								// +0x20, LivingWorldLogic::findCityArmy 0x002B3187
	unsigned char m_unk0x24[0x2C - 0x24];
	Int m_trackedRegionID;							// +0x2C, compared against getRegionID
	Int m_turnsInRegion;							// +0x30
	Coord2D m_trackedPos;							// +0x34
	Coord2D m_targetPos;							// +0x3C, compared against the current position
	Real m_posX;								// +0x44, getRegion 0x00318C32
	Real m_posY;								// +0x48
	unsigned char m_unk0x4C[0x54 - 0x4C];
	Int m_ownerPlayerID;							// +0x54, isOwnedBy 0x00318CEB and setter 0x0031911F
	unsigned char m_statusFlag;						// +0x58
	unsigned char m_unk0x59[0x60 - 0x59];
	AudioHandle m_soundHandle;						// +0x60, removed by stopSound 0x00318BEB
	bool m_iconShown;							// +0x64, 0x00318C05 forwards changes to icon slots 3 and 4
	unsigned char m_unk0x65[0x70 - 0x65];
	Int m_iconValue;							// +0x70, 0x00318BC6 forwards changes to the icon
	unsigned char m_unk0x74[0x78 - 0x74];
	union
	{
		Int m_unk0x78;							// +0x78, passed to 0x0023D007 by removeArmy (the map spells its argument int)
		ArmySummary *m_summary;					// the same field: the army's summary, whose entries the troop rows look up
	};
	unsigned char m_unk0x7C[0x88 - 0x7C];
	LivingWorldArmyIcon *m_icon;						// +0x88
	LivingWorldRegion *m_region;						// +0x8C, cached by getRegion 0x00318C32
	unsigned char m_unk0x90[0x98 - 0x90];
};

typedef char LivingWorldArmySizeCheck[sizeof(LivingWorldArmy) == 0x98 ? 1 : -1];

// Saves the armies a vector owns, or creates them again on load (LivingWorldLogic saves its city armies so).
void XferOwningLivingWorldArmyVec(Xfer *xfer, _STL::vector<LivingWorldArmy *> *armies);
