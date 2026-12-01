// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00656C70 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00656C70 size=7 name=?get@Rva00656C70DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656C90 size=56 name=?get@Rva007E9CE0@@QAEPAURva007E9CE0Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656CD0 size=27 name=?get@Rva007E9D20Owner@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656CF0 size=33 name=?getText@Rva007E9D40Owner@@QAEPADXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656D20 size=56 name=?get@Rva007E9D70@@QAEPAURva007E9D70Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656D60 size=56 name=?get@Rva007E9DB0@@QAEPAURva007E9DB0Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656DA0 size=56 name=?get@Rva007E9DF0@@QAEPAURva007E9DF0Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656DE0 size=56 name=?get@Rva007E9E30@@QAEPAURva007E9E30Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656E20 size=56 name=?get@Rva007E9E70@@QAEPAURva007E9E70Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656E60 size=36 name=?bfmeGetBZA@BfmeThingBZA@@QAEPAVBfmeCacheBZA@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656E90 size=16 name=?bfmeGoBCE@BfmeThingBCE@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656EA0 size=56 name=?get@Rva007E9EF0@@QAEPAURva007E9EF0Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656EE0 size=56 name=?get@Rva007E9F30@@QAEPAURva007E9F30Cached@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656F20 size=7 name=?get@Rva00656F20DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656F30 size=7 name=?get@Rva00656F30DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656F40 size=7 name=?get@Rva00656F40DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00656F50 size=17 name=?dispatch@Rva007E9FA0Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include "fesl/FeslHub.h"
#include "fesl/FeslSession.h"

AriesUdp *createAriesUdp();

FeslChannel *FeslSession::getChannel() const
{
	return m_channel;
}

void FeslHub::createTransport()
{
	m_transport = createAriesUdp();
}

FeslSession *FeslHub::getSession() const
{
	return m_session;
}

FeslService *FeslHub::getSecondaryService() const
{
	return m_secondaryService;
}

FeslService *FeslHub::getTertiaryService() const
{
	return m_tertiaryService;
}
