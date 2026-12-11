#pragma once

#include "Common/GameMemory.h"

namespace EA
{
namespace Allocator
{

// State prefix used by the debug allocator accessors. The trailing hash table
// is not needed by these operations.
class GeneralAllocatorDebug : public GeneralAllocator
{
public:
    struct Metrics
    {
        unsigned __int64 mnAllocationCount;
        unsigned __int64 mnAllocationCountTotal;
        unsigned __int64 mnAllocationCountMax;
        unsigned __int64 mnAllocationVolume;
        unsigned __int64 mnAllocationVolumeTotal;
        unsigned __int64 mnAllocationVolumeMax;
        unsigned __int64 mnFreeCountTotal;
        unsigned __int64 mnFreeVolumeTotal;
    };

    void SetAllocator(GeneralAllocator *allocator);
    unsigned __int64 GetAllocationCount() const;
    unsigned int GetUsableSize(const void *data);

protected:
    bool VerifyDelayedFreeFill(const Chunk *chunk);
    int CheckDelayedFreeChunk(const Chunk *chunk);

private:
    bool mbDebugInitialized;
    unsigned int mnDebugDataFlags;
    unsigned int mnNextDebugDataFlags;
    const char *mpNextAllocationName;
    const char *mpNextAllocationFile;
    int mnNextAllocationLine;
    unsigned char mReservedDebugState[12];
    float mfGuardSizeRatio;
    unsigned int mnMinGuardSize;
    unsigned int mnMaxGuardSize;
    unsigned int mnDelayedFreePolicy;
    int mnDelayedFreePolicyValue;
    Chunk mDelayedFreeList;
    unsigned int mnDelayedFreeCount;
    unsigned int mnDelayedFreeVolume;
    bool mbMetricsEnabled;
    unsigned __int64 mnAllocationCount;
    Metrics mMetrics[4];
    unsigned int mnLastAllocationTime;
    unsigned int mnLastFreeTime;
    GeneralAllocator *mpDebugAllocator;
};

}
}
