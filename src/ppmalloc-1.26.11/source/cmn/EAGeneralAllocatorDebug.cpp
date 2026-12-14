// platformsdk
#include <windows.h>
#include <string.h>
#include "PPMalloc/EAGeneralAllocatorDebug.h"

// cl: /O2
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O006C1790 name-evidence=pp1/pp4: PPMalloc 1.26.11
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x006C1790 size=21 name=?GetPPMallocDebugTime@Allocator@EA@@YAIXZ evidence=X:map request tier=B hypothesis:K
namespace EA
{
namespace Allocator
{

unsigned int GetPPMallocDebugTime()
{
    return GetTickCount() / 1000;
}

}
}

// FUNCTION: BFME2 0x006C17B0 size=144 name=?Clear@HashTable@GeneralAllocatorDebug@Allocator@EA@@QAEX_N0@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1840 size=14 name=?Nuke@HashTable@GeneralAllocatorDebug@Allocator@EA@@QAEXXZ evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1850 size=70 name=?Find@HashTable@GeneralAllocatorDebug@Allocator@EA@@QBE_NPBXPAPAPAD@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C18A0 size=125 name=?Remove@HashTable@GeneralAllocatorDebug@Allocator@EA@@QAE_NPBX_N@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1920 size=204 name=?ReHash@HashTable@GeneralAllocatorDebug@Allocator@EA@@QAE_NI@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C19F0 size=94 name=?Init@GeneralAllocatorDebug@@QAE_NPAXI_N000@Z evidence=N:ledger tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1A50 size=35 name=?rva006C1A50@GeneralAllocatorDebug@@QAEXH@Z evidence=S:strong (caller-this+position+layout) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1A80 size=26 name=?SetAllocator@GeneralAllocatorDebug@Allocator@EA@@QAEXPAVGeneralAllocator@23@@Z evidence=X:map request tier=B hypothesis:K
namespace EA
{
namespace Allocator
{

void GeneralAllocatorDebug::SetAllocator(GeneralAllocator *allocator)
{
    if (allocator)
        mpDebugAllocator = allocator;
    else
        mpDebugAllocator = this;
}

}
}

// FUNCTION: BFME2 0x006C1AA0 size=168 name=?GetMetrics@GeneralAllocatorDebug@Allocator@EA@@QAEABUMetrics@123@W4MetricType@123@@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1B50 size=13 name=?GetAllocationCount@GeneralAllocatorDebug@Allocator@EA@@QBE_KXZ evidence=X:map request tier=B hypothesis:K
namespace EA
{
namespace Allocator
{

unsigned __int64 GeneralAllocatorDebug::GetAllocationCount() const
{
    return mnAllocationCount;
}

}
}

// FUNCTION: BFME2 0x006C1B60 size=114 name=?SetOption@GeneralAllocatorDebug@Allocator@EA@@QAEXHH@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1BE0 size=219 name=?FormatPlace@GeneralAllocatorDebug@Allocator@EA@@IBEIPADIPBDH1@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1CC0 size=71 name=?MallocInternal@GeneralAllocatorDebug@Allocator@EA@@IAEPAXIH@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1D10 size=59 name=?GetUsableSize@GeneralAllocatorDebug@Allocator@EA@@QAEIPBX@Z evidence=X:map request tier=B hypothesis:K
unsigned int EA::Allocator::GeneralAllocatorDebug::GetUsableSize(const void *data)
{
    const char *bytes = static_cast<const char *>(data);
    unsigned int flags;
    memcpy(&flags, bytes - 4, sizeof(flags));
    if (!(flags & 0x80000000))
    {
        unsigned int size;
        if (!(flags & 2))
            size = (flags & 0x7ffffff8) + 4;
        else
            size = flags & 0x7ffffff8;
        const char *trailer = bytes + size - 10;
        unsigned short debugSize;
        memcpy(&debugSize, trailer, sizeof(debugSize));
        const char *end = trailer - debugSize;
        if (end >= bytes)
            return end - bytes;
    }
    return GeneralAllocator::GetUsableSize(data);
}

// FUNCTION: BFME2 0x006C1D60 size=93 name=?rva006C1D60@GeneralAllocatorDebug@@QAE_NI_N@Z evidence=S:strong (caller-this) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1DC0 size=84 name=?rva006C1DC0@GeneralAllocatorDebug@@QAEHI@Z evidence=S:strong (caller-this) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1E20 size=139 name=?ValidateAddress@GeneralAllocatorDebug@Allocator@EA@@QBE_NPBX_N@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1EB0 size=172 name=?SetGuardSize@GeneralAllocatorDebug@Allocator@EA@@QAEXMII@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1F60 size=113 name=?rva006C1F60@GeneralAllocatorDebug@@QAEHI@Z evidence=S:strong (caller-this) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C1FE0 size=45 name=?GetDebugDataLengthInternal@GeneralAllocatorDebug@Allocator@EA@@IBEIPBDIPAPAX@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C2010 size=143 name=?GetDebugDataInternal@GeneralAllocatorDebug@Allocator@EA@@IBEPAXPBDIGPAXIPAI@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C20A0 size=261 name=?SetDebugDataInternal@GeneralAllocatorDebug@Allocator@EA@@IAEPAXPADIGPBXI@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C21B0 size=10 name=??1HashTable@GeneralAllocatorDebug@Allocator@EA@@QAE@XZ evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C21C0 size=118 name=?Insert@HashTable@GeneralAllocatorDebug@Allocator@EA@@QAE_NPBXPAD@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C2240 size=48 name=?HashFreeFunction@GeneralAllocatorDebug@Allocator@EA@@KAXPAX0@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C2270 size=659 name=?GetDebugInfoForAllocation@GeneralAllocatorDebug@Allocator@EA@@IAEXAAUDebugDataInfo@123@IHII@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C2510 size=214 name=?GetDebugDataLength@GeneralAllocatorDebug@Allocator@EA@@QAEIPBXW4DebugDataLocation@123@PAPAX@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C25F0 size=246 name=?GetDebugData@GeneralAllocatorDebug@Allocator@EA@@QBEPAXPBXGPAXIPAIW4DebugDataLocation@123@@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C26F0 size=934 name=?CollectMetrics@GeneralAllocatorDebug@Allocator@EA@@IAEXPBUChunk@GeneralAllocator@23@_N@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C2AA0 size=638 name=?SetFillValues@GeneralAllocatorDebug@Allocator@EA@@QAEXEEEEE@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C2D20 size=645 name=?rva006C2D20@GeneralAllocatorDebug@@QAEHPBD0I@Z evidence=S:strong (caller-this+position) tier=B hypothesis:name:invented
// FUNCTION: BFME2 0x006C2FB0 size=100 name=?rva006C2FB0@GeneralAllocatorDebug@@QAEXPBD0@Z evidence=X:proven (caller-this+position) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3020 size=156 name=?VerifyGuardFill@GeneralAllocatorDebug@Allocator@EA@@IBE_NPBUChunk@GeneralAllocator@23@_N1@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C30C0 size=155 name=?VerifyDelayedFreeFill@GeneralAllocatorDebug@Allocator@EA@@IAE_NPBUChunk@GeneralAllocator@23@@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3160 size=28 name=?CheckDelayedFreeChunk@GeneralAllocatorDebug@Allocator@EA@@IAEHPBUChunk@GeneralAllocator@23@@Z evidence=X:map request tier=B hypothesis:K
int EA::Allocator::GeneralAllocatorDebug::CheckDelayedFreeChunk(const Chunk *chunk)
{
    int errors = 0;
    if (!VerifyDelayedFreeFill(chunk))
        ++errors;
    return errors;
}

// FUNCTION: BFME2 0x006C3180 size=150 name=?FreeDelayedFreeChunk@GeneralAllocatorDebug@Allocator@EA@@IAEXPBUChunk@GeneralAllocator@23@@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3220 size=429 name=?ValidateHeap@GeneralAllocatorDebug@Allocator@EA@@QAE_NW4HeapValidationLevel@GeneralAllocator@23@@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C33D0 size=643 name=?rva006C33D0@GeneralAllocatorDebug@@QAEXHH@Z evidence=X:proven (caller-this+position+layout) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3660 size=370 name=?Free@GeneralAllocatorDebug@Allocator@EA@@QAEXPAX@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C37E0 size=43 name=?TraceAllocatedMemory@GeneralAllocatorDebug@Allocator@EA@@QAEXP6AXPBDPAX@Z11I@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3810 size=43 name=?TakeSnapshot@GeneralAllocatorDebug@Allocator@EA@@QAEPAXH_NPAXI@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3840 size=138 name=?SetDelayedFreePolicy@GeneralAllocatorDebug@Allocator@EA@@QAEXW4DelayedFreePolicy@123@H@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C38D0 size=99 name=?Shutdown@GeneralAllocatorDebug@Allocator@EA@@QAE_NXZ evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3940 size=146 name=?rva006C3940Alloc@GeneralAllocatorDebug@@QAEPAXI@Z evidence=X:proven (caller-this+position) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C39E0 size=10 name=?ClearDelayedFreeList@GeneralAllocatorDebug@Allocator@EA@@QAEXXZ evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C39F0 size=191 name=?rva006C39F0@GeneralAllocatorDebug@@QAE_NIIIPAX@Z evidence=X:proven (caller-this+position+layout) tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3AB0 size=514 name=?SetDebugData@GeneralAllocatorDebug@Allocator@EA@@QAEPAXPAXGPBXIW4DebugDataLocation@123@@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3D20 size=15 name=?HashAllocationFunction@GeneralAllocatorDebug@Allocator@EA@@KAPAXIPAX@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C3D30 size=903 name=?SetDebugInfoForAllocation@GeneralAllocatorDebug@Allocator@EA@@IAE_NAAUDebugDataInfo@123@PAX_N@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C40C0 size=369 name=?Malloc@GeneralAllocatorDebug@Allocator@EA@@QAEPAXIH@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4240 size=184 name=?MallocDebug@GeneralAllocatorDebug@Allocator@EA@@QAEPAXIHIPBD0H@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4300 size=348 name=?MallocAligned@GeneralAllocatorDebug@Allocator@EA@@QAEPAXIIIH@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4460 size=194 name=?MallocAlignedDebug@GeneralAllocatorDebug@Allocator@EA@@QAEPAXIIIHIPBD0H@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4530 size=319 name=?Calloc@GeneralAllocatorDebug@Allocator@EA@@QAEPAXIIH@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4670 size=189 name=?CallocDebug@GeneralAllocatorDebug@Allocator@EA@@QAEPAXIIHIPBD0H@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4730 size=798 name=?Realloc@GeneralAllocatorDebug@Allocator@EA@@QAEPAXPAXIH@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4A50 size=444 name=??0GeneralAllocatorDebug@@QAE@PAXI_N000@Z evidence=N:ledger tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4CD0 size=124 name=?initDbghelp@Rva006C4CD0Helper@@QAEXXZ evidence=?:placeholder tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4D50 size=43 name=?uninitDbghelp@Rva006C4CD0Helper@@QAEXXZ evidence=?:placeholder tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4D80 size=169 name=?getSymbolName@Rva006C4CD0Helper@@QAE_NKPADK@Z evidence=?:placeholder tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4E30 size=27 name=?InitCallstack@Allocator@EA@@YAXXZ evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4E50 size=61 name=?ShutdownCallstack@Allocator@EA@@YAXXZ evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4E90 size=261 name=?DescribeData@Allocator@EA@@YA_NPBXIPADI@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C4FA0 size=297 name=?GetCallStack@Allocator@EA@@YAIQAPAXI@Z evidence=X:map request tier=B hypothesis:K
// FUNCTION: BFME2 0x006C50D0 size=546 name=?DescribeCallStack@Allocator@EA@@YAIQAPBXIPADI@Z evidence=X:map request tier=B hypothesis:K
