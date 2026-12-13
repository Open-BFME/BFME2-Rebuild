// cl: /O2 /G6
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0070F5C0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Apt/AptCharacter.h"
#include "Apt/AptAnimationPoolData.h"
#include "Apt/AptActionQueueC.h"
#include "Apt/AptInputTables.h"
// FUNCTION: BFME2 0x0070F5C0 size=184 name=?runFrameControls@AptMovie@@QAEXPAVAptCIH@@H@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0070F680 size=96 name=?queueFrameActions@AptMovie@@QAEXPAVAptCIH@@H@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void AptMovie::queueFrameActions(AptCIH *cih, int nFrame)
{
    for (int i = 0; i < pFrames[nFrame].count; ++i) {
        AptControl *control = pFrames[nFrame].controls[i];
        if (control->eType == AptControlType_DoAction)
            g_pAptAnimationPoolData->mpActionQueue->enqueueAction(&control->doAction, cih, 0x200000, g_nAptInputActionArgument);
    }
}
