// MineshaftPortalNetworkManager.h: the subsystem that groups each player's mineshaft portal waypoints.
// Target facts: GameEngine::init allocates 0x1C bytes for it; constructor 0x003733C8 builds SubsystemInterface, stores
// Snapshot's table at +0x0C and constructs the map at +0x10. Tables 0x00817E14 (SubsystemInterface) and 0x00817E04
// (Snapshot).
#pragma once
#ifndef BFME2_MINESHAFT_PORTAL_NETWORK_MANAGER_H
#define BFME2_MINESHAFT_PORTAL_NETWORK_MANAGER_H

#include <map>
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class Player;
class Rva0037307F;		// one player's portals, 0x10 bytes: waypoint IDs and a Bool at +0x0C (constructor 0x0037307F, filled by 0x00373871)
class Waypoint;
class Xfer;

class MineshaftPortalNetworkManager : public SubsystemInterface, public Snapshot
{
public:
	MineshaftPortalNetworkManager();						// 0x003733C8
	virtual ~MineshaftPortalNetworkManager();				// 0x0037381C

	virtual void init() {}									// slot 1 of table 0x00817E14: the shared empty body 0x000B3FD0
	virtual void reset();									// 0x003734C0
	virtual void update();									// 0x003734FD
	virtual void xfer(Xfer *xfer);							// 0x003732BF

	void addWaypoint(Waypoint *waypoint, Player *player);	// 0x00373871

protected:
	virtual void loadPostProcess() {}						// slot 1 of table 0x00817E04: the shared empty body 0x000B3FD0
	virtual const char *GetSnapshotName() const;			// 0x00373411

	_STL::map<Int, Rva0037307F *> m_unk0x10;				// +0x10, by player index
};

typedef char MineshaftPortalNetworkManagerSize[(sizeof(MineshaftPortalNetworkManager) == 0x1C) ? 1 : -1];

extern MineshaftPortalNetworkManager *TheMineshaftPortalNetworkManager;

#endif
