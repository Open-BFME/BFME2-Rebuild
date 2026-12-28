// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0056DC76 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "GameClient/AptOnlineLogin.h"

void Rva00516E92Enable(void);

// FUNCTION: BFME2 0x0056DC76 size=8 name=?rva0056DC76@Rva0056DC76@@QAEXPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056DC7E size=10 name=?rva0056DC7E@Rva00527D7E@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056DCA4 size=14 name=?rva0056dca4@@YAXPAVGameWindow@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0056DCB7 size=8 name=?CancelLogin@Login@AptOnline@@QAEXPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptOnline::Login::CancelLogin(const char *)
{
	Rva00516E92Enable();
}
// FUNCTION: BFME2 0x0056DCBF size=83 name=?rva0056DCBF@AptOnlineLogin@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// Enables or disables the four input controls and stores the state.
void AptOnlineLogin::rva0056DCBF(bool enable)
{
	m_unk0xCE = enable;
	if (m_emailCombo)
		m_emailCombo->winEnable(enable);
	if (m_nicknameCombo)
		m_nicknameCombo->winEnable(enable);
	if (m_passwordEntry)
		m_passwordEntry->winEnable(enable);
	if (m_rememberInfo)
		m_rememberInfo->winEnable(enable);
}
