// cl: /O2 /G6 /EHsc- /GS
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O0066CAD0 name-evidence=F
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "fesl/gamebrowser.h"

// FUNCTION: BFME2 0x0066CAD0 size=178 name=?connect@Rva008006C0Owner@@QAEHPBD0H@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CB90 size=174 name=?onConnectReply@Rva00800780Owner@@QAEXPAVRva007E8810Message@@@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CC40 size=25 name=?forwardToDRoute@Rva0066CC40Owner@@QAEXPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CC60 size=49 name=?bfmeFind@Gen_00800880@@QAEPAVBfmeSlotFB@@PAX@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
BfmeSlotFB* Gen_00800880::bfmeFind(void* key)
{
    for (int i = 0; i < 8; ++i)
    {
        if (m_slots[i].m_key == key)
            return &m_slots[i];
    }
    return 0;
}

// FUNCTION: BFME2 0x0066CCA0 size=17 name=?clearFields@Rva008008C0Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CDE0 size=53 name=?bfmeGo1045B@BfmeB1045@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CE20 size=225 name=?rva00800a40@Rva00800920Owner@@QAEHPAXEH@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CF10 size=58 name=?releaseProbe@Rva00800920Owner@@QAEXPAUProbeSlot@@@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CF50 size=90 name=?bfmeGo@Rva00800B70Owner@@QAEPAXE@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066CFB0 size=164 name=?bfmeDo1052@BfmeH1052@@QAEXHPAVBfmeI1052@@H@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066D060 size=21 name=?forward00800C80@BfmeH1052@@QAEXPAUBfmeRecord00800C80@@@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
void BfmeH1052::forward00800C80(BfmeRecord00800C80* record)
{
    bfmeDo1052(1, &record->m_address, record->m_transactionId);
}

// FUNCTION: BFME2 0x0066D080 size=38 name=?bfmeGo1052H@BfmeH1052@@QAEXPAVBfmeI1052@@@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066D0B0 size=132 name=?bfmeFreeVNC@BfmeMgrVNC@@QAEXPAVBfmeKeyVNC@@@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066D140 size=227 name=?notifyEcho@FeslEchoNotifier@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066D230 size=230 name=?onDispatch@Rva00800E50Owner@@QAEXPAURva00800E50Header@@@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0066D320 size=251 name=?update@Rva00800F40PendingProbeUpdate@@QAEXI@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
