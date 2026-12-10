// cl: /O1
#include "GameClient/AptMessageBoxMovieClip.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0054D438 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0054D438 size=121 name=?prompt@Rva0054D438Prompt@@QAE_NHABVUnicodeString@@0UTreeHintRef00217D4C@@1@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool AptMessageBoxMovieClip::Impl::prompt(int type, const UnicodeString &title, const UnicodeString &message,
	AptRef<Callback> onButton, AptRef<Callback> onPhase)
{
	if (prompt(type, title, message, onButton))
		m_phaseSlot = onPhase;
	return false;
}

// FUNCTION: BFME2 0x0054D4CD size=125 name=?prompt@Rva0054D4CDPrompt@@QAE_NHABVUnicodeString@@0UTreeHintRef00217D4C@@1@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool AptMessageBoxMovieClip::prompt(int type, const UnicodeString &title, const UnicodeString &message,
	AptRef<Callback> onButton, AptRef<Callback> onPhase)
{
	return m_impl->prompt(type, title, message, onButton, onPhase);
}
