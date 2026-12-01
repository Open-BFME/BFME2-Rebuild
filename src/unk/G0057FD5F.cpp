// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0057FD5F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/AptMpGameSetup.h"
#include "GameClient/AptMessenger.h"
// FUNCTION: BFME2 0x0057FD5F size=15 name=?rva0057FD5F@Rva0057FD5F@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0057FD5F::rva0057FD5F()
{
	if (m_list != 0)
		m_list->rva005AFCB4(true);
}
// FUNCTION: BFME2 0x0057FD6E size=13 name=?rva0057FD6E@AptMpChat@@QAEXXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
void AptMpChat::rva0057FD6E()
{
	if (m_list != 0)
		m_list->rva005AFC92();
}
// FUNCTION: BFME2 0x0057FD7B size=25 name=?rva0057FD7B@AptMpChat@@QAE_NIII@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
bool AptMpChat::rva0057FD7B(unsigned int msg, unsigned int data1, unsigned int data2)
{
	if (m_list != 0 && m_listReady)
		return m_list->rva005B00C8(msg, data1, data2);
	return false;
}
// FUNCTION: BFME2 0x0057FD94 size=13 name=?rva0057FD94@AptMpChat@@QAEXXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
void AptMpChat::rva0057FD94()
{
	if (m_list != 0)
		m_list->rva005AFCFF();
}
// FUNCTION: BFME2 0x0057FDA1 size=15 name=?rva0057FDA1@AptMpChat@@QAE_NXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
bool AptMpChat::rva0057FDA1()
{
	if (m_list == 0)
		return false;
	return m_list->rva005AFD2E();
}
// FUNCTION: BFME2 0x0057FDB0 size=15 name=?rva0057FDB0@AptMpChat@@QAEX_N@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
void AptMpChat::rva0057FDB0(bool flag)
{
	if (m_list != 0)
		m_list->rva005AFCB4(flag);
}
