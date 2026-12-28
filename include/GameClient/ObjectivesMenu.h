// ObjectivesMenu.h: the snapshot named "ObjectivesMenu" that belongs to the objectives screen.
#pragma once
#ifndef BFME2_OBJECTIVESMENU_H
#define BFME2_OBJECTIVESMENU_H

#include "Common/Snapshot.h"

class ObjectivesMenu : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;	// slot 2
};

ObjectivesMenu *Rva004E4312GetRoute();	// returns the static ObjectivesMenu at VA 0x00E0445C

#endif
