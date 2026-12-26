#pragma once
#include "Apt/AptObject.h"
#include "Apt/GperfWord.h"

class EAStringC;

// The built-in Stage object. SIZE 0x20: an AptObject with no members of its own. Type id 39 (AptVFT_Stage); its vtable
// is AptObject's with objectMemberLookup (slot 7) and the deleting destructor replaced.
class AptStage : public AptObject
{
public:
    AptStage();
    virtual AptValue *objectMemberLookup(AptValue *const self, const EAStringC *const name) const;
};

typedef char AptStageSize[(sizeof(AptStage) == 0x20) ? 1 : -1];
extern float (__cdecl *g_aptGetStageHeightSlot)(); // retail assert text: gAptFuncs.pfnGetStageHeight
extern float (__cdecl *g_aptGetStageWidthSlot)();  // retail assert text: gAptFuncs.pfnGetStageWidth
const BfmeW1228 *bfmeFind1228(const char *str, unsigned int len); // looks up a Stage member name; 0 if there is none
