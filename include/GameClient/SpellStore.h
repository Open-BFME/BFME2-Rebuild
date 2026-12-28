#pragma once

#include "Common/Snapshot.h"

// The spell store's saved state: only whether the store was opened.
class SpellStore : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	bool m_opened;  // +0x04
};

SpellStore *Rva0043CCC2Get();	// returns the static SpellStore at VA 0x00E03318
