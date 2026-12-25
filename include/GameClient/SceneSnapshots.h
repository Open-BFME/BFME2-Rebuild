#pragma once
#ifndef BFME2_SCENESNAPSHOTS_H
#define BFME2_SCENESNAPSHOTS_H

#include "Common/Snapshot.h"

class TerrainVisual : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class W3DFloorBuffer : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class W3DBuffLogic : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
