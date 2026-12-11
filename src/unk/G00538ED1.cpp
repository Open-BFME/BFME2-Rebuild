// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00538ED1 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/LivingWorldArmyLine.h"
#include "Common/GameMemory.h"
#include "WWMath/Vector3.h"
#include <new>

// FUNCTION: BFME2 0x00538ED1 size=36 name=?rva00538ED1@Rva00538E22@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00538EF5 size=27 name=?rva00538EF5@Rva00538EF5@@QAEXABVRva00318B5C@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00538F6B size=323 name=?rva00538F6B@LivingWorldArmyLine@@QAEXPAX000@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005390AE size=147 name=?allocatePoints@LivingWorldArmyLine@@QAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void LivingWorldArmyLine::allocatePoints(unsigned int count)
{
	freeBlock(m_points);
	m_count = count;
	if (m_count < 2)
		m_count = 2;
	m_points = new Vector3[m_count];
	for (unsigned int i = 0; i < m_count; ++i)
	{
		m_points[i].Z = 0.0f;
		m_points[i].Y = 0.0f;
		m_points[i].X = 0.0f;
	}
}

// FUNCTION: BFME2 0x00539141 size=17 name=?rva00539141@LivingWorldArmyLine@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0053916B size=7 name=?get@Rva0053916BFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00539172 size=55 name=?contains@Rva00539172List@@QAE_NH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005391A9 size=42 name=?rva005391A9@Rva005391A9@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005391D3 size=42 name=?rva005391D3@Rva0053947D@@UAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005391FD size=42 name=?rva005391FD@Rva005391FD@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00539227 size=42 name=?rva00539227@Rva005391FD@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00539251 size=48 name=?rva00539251@Rva0053947D@@UAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00539281 size=65 name=?rva00539281@Rva00539281@@QAEXEH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005392C2 size=42 name=?rva005392C2@Rva005392C2@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005392EC size=42 name=?rva005392EC@Rva0053947D@@UAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00539316 size=112 name=?rva00539316@Rva0053947D@@UAEXPBUVector3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
