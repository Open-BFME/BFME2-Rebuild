#pragma once

#include "Common/Snapshot.h"

class ScoredKillEvaAnnouncer : public Snapshot
{
protected:
    virtual const char *GetSnapshotName() const;
};
