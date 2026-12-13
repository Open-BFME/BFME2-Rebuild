// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000CAFA6 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <math.h>
#include <stdio.h>
#include <limits.h>
#include "GameClient/W3DSupplyDraw.h"
#include "GameLogic/Module/W3DSupplyDrawModuleData.h"
#include "GameClient/Drawable.h"
#include "Common/MinMax.h"

template <class T> inline const T &greaterOf(const T &a, const T &b)
{
	return a > b ? a : b;
}

// FUNCTION: BFME2 0x000CAFA6 size=328 name=?updateDrawModuleSupplyStatus@W3DSupplyDraw@@UAEXHH@Z evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
void W3DSupplyDraw::updateDrawModuleSupplyStatus(Int maxSupply, Int currentSupply)
{
	const ModuleData *moduleData = getModuleData();
	AsciiString boneName = static_cast<const W3DSupplyDrawModuleData *>(moduleData)->m_supplyBonePrefix;
	if (m_totalBones == -1)
	{
		m_totalBones = getDrawable()->getPristineBonePositions(boneName.str(), 1, NULL, NULL, INT_MAX, 0);
		m_lastNumberShown = m_totalBones;
	}

	Int bonesToShow = ceil(m_totalBones * (currentSupply / (Real)maxSupply));
	bonesToShow = minOf(bonesToShow, m_totalBones);

	if (bonesToShow != m_lastNumberShown)
	{
		Int lowIndex = minOf(m_lastNumberShown, bonesToShow);
		Int highIndex = greaterOf(m_lastNumberShown, bonesToShow);
		Bool hide = bonesToShow < m_lastNumberShown;
		for (Int currentIndex = lowIndex + 1; currentIndex <= highIndex; ++currentIndex)
		{
			char buffer[16];
			sprintf(buffer, "%s%02d", boneName.str(), currentIndex);
			vslot34(AsciiString(buffer), !hide, FALSE, 0.0f, 0.0f);
		}
		m_lastNumberShown = bonesToShow;
	}
}

// FUNCTION: BFME2 0x000CB0EE size=17 name=?rva000CB0EE@Rva000CB0EEPointerView@@QBEPAEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000CB0FF size=4 name=?get@Rva000CB0FFFildField@@QBENXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000CB103 size=25 name=?isBitSet@Rva000CB103@@QBE_NH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000CB11C size=19 name=?rva000CB11C@Rva000CB103@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000CB12F size=4 name=?get@Rva000CB12FByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
