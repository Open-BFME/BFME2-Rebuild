// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0057F34D name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0057F34D size=92 name=?rva0057F34D@Rva0057F34D@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0057F3A9 size=113 name=?rva0057F3A9@Rva0057F2DE@@QAE?AVUnicodeString@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "GameClient/AptMpGameSetup.h"
#include "GameClient/GadgetComboBox.h"
void _bfme_closeAptScreen(const AsciiString &name);

void Rva0057F34D::rva0057F34D()
{
	m_unk0xA8 = false;
	rva0052493F();
	_bfme_closeAptScreen(AsciiString("AptMpClans::InitGadgets"));
	m_clanCombo = 0;
	m_playersList = 0;
}

UnicodeString Rva0057F2DE::rva0057F3A9()
{
	if (m_clanCombo == 0)
		return UnicodeString::TheEmptyString;
	UnicodeString text = GadgetComboBoxGetText(m_clanCombo);
	text.trim();
	return text;
}
