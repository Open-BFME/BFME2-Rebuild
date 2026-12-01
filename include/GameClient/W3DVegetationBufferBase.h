// W3DVegetationBufferBase.h: the abstract vegetation buffer's save-game face.
// Snapshot is the primary base: slot 1 loadPostProcess stays pure, slot 2
// names the block and slot 3 transfers only the version. Retail appends two
// further slots (one pure, one empty) that are not reconstructed yet.
#pragma once
#ifndef BFME2_W3D_VEGETATION_BUFFER_BASE_H
#define BFME2_W3D_VEGETATION_BUFFER_BASE_H

#include "Common/Snapshot.h"

class Xfer;

class W3DVegetationBufferBase : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;	// slot 2
	virtual void xfer(Xfer *xfer);					// slot 3
};

#endif
