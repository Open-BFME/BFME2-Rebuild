// cl: /O2 /G6 /EHsc- /GS
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O00656F70 name-evidence=F
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "fesl/ServiceHubFacade.h"

// FUNCTION: BFME2 0x00656F70 size=221 name=?begin@Rva007E9FC0Owner@@QAEXHPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657050 size=118 name=?notify@T_007ea120@@QAEXPAX@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006570D0 size=458 name=?m@T_007ea120@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006572A0 size=8 name=?rva006572A0@Rva006572A0@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void ServiceHubFacade::pump()
{
	m_state->pump();
}
// FUNCTION: BFME2 0x006572B0 size=20 name=?forwardSentinel@Rva007EA0A0Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006572D0 size=89 name=?bind@Rva007EA320Owner@@QAEXPAX0@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657330 size=89 name=?bind@Rva007EA380Owner@@QAEXPAX0@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657390 size=28 name=?setPrefix@Rva007EA3E0Owner@@QAEXPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006573B0 size=99 name=?set@Rva006573B0Holder@@QAEXPBD00@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657420 size=28 name=?set@Rva00657420Holder@@QAEXPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657440 size=42 name=?set@Rva007EA490Owner@@QAEXHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void ServiceHubFacade::setLimits(int a, int b, int c)
{
	m_state->m_limitA = a;
	m_state->m_limitB = b;
	m_state->m_limitC = c;
}
// FUNCTION: BFME2 0x00657470 size=16 name=?set@Rva00657470Holder@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void ServiceHubFacade::setFlag(unsigned char flag)
{
	m_state->m_flag = flag;
}
// FUNCTION: BFME2 0x00657480 size=28 name=?set@Rva00657480Holder@@QAEXPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006574A0 size=44 name=?bfmeRunRE@BfmeThingRE@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006574D0 size=44 name=?bfmeRunRG@BfmeThingRG@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657500 size=60 name=?add@ServiceHubImpl@@QAEXPAVRva00803080@@@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657540 size=72 name=?remove@Rva007EAServiceList@@QAEXPAVRva00803080@@@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657590 size=87 name=?m@T_007ea5e0@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006575F0 size=8 name=?rva006575F0@Rva006575F0@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void ServiceHubFacade::flush()
{
	m_state->flush();
}
// FUNCTION: BFME2 0x00657600 size=7 name=?get@Rva00657600LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
char *ServiceHubState::getSecret()
{
	return m_secret;
}
// FUNCTION: BFME2 0x00657610 size=17 name=?getPlatform@Gen_007ea670@@QAEPADXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657630 size=4 name=?get@Rva00657630LeaField@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
char *ServiceHubState::getFieldA()
{
	return m_fieldA;
}
// FUNCTION: BFME2 0x00657640 size=4 name=?get@Rva00657640LeaField@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
char *ServiceHubState::getFieldB()
{
	return m_fieldB;
}
// FUNCTION: BFME2 0x00657650 size=7 name=?get@Rva00657650LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
char *ServiceHubState::getFieldC()
{
	return m_fieldC;
}
// FUNCTION: BFME2 0x00657910 size=36 name=?getText@Rva007EA970Owner@@QAEPADXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657940 size=30 name=?getValue@Rva00657940Owner@@QAEHXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657960 size=164 name=?init@ServiceHubImpl@@QAEXXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657A10 size=163 name=?prepare@Rva007EAA70Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657AC0 size=22 name=?bfmeGoECKa@BfmeThingECKa@@QAEPAXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657AE0 size=163 name=?prepare@Rva007EAB40Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657B90 size=22 name=?bfmeGoECKb@BfmeThingECKb@@QAEPAXXZ evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657BB0 size=20 name=?rva007EAC10BeginCallback@@YAXPAVRva007E9FC0Owner@@HPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657BD0 size=193 name=?send@Rva007EAC30Owner@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657CA0 size=8 name=?rva00657CA0@Rva00657CA0@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void ServiceHubFacade::sendA(int value)
{
	m_state->sendA(value);
}
// FUNCTION: BFME2 0x00657CB0 size=20 name=?rva007EAD10BindCallback@@YAXPAVRva007EA320Owner@@PAX1@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657CD0 size=83 name=?send@Rva007EAD30Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657D30 size=8 name=?rva00657D30@Rva00657D30@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void ServiceHubFacade::sendB()
{
	m_state->sendB();
}
// FUNCTION: BFME2 0x00657D40 size=20 name=?rva007EADA0BindCallback@@YAXPAVRva007EA380Owner@@PAX1@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657D60 size=83 name=?send@Rva007EADC0Owner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00657DC0 size=8 name=?rva00657DC0@Rva00657DC0@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void ServiceHubFacade::sendC()
{
	m_state->sendC();
}
