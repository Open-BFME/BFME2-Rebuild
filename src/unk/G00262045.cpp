#include "GameLogic/Path.h"
#include "GameLogic/PathNode.h"
#include "GameClient/DisplayStringManager.h"
#include "GameClient/DisplayString.h"
#include "Common/Rva002620ADIntGetter.h"
#include "Common/Rva002620B6IntFloatField.h"
#include "Common/Rva002620C7DwordSlot.h"
#include "Common/Rva002620D4DwordField.h"
#include "Common/Rva002620DBIntPairField.h"
#include "Common/Rva002620F3DwordField.h"
#include "Common/Rva002620FADwordOrSetter.h"
#include "Common/Rva002620FECmpBoolField.h"
#include "Common/Rva0016A490.h"
#include "Common/Rva00262117NullOrZero.h"
#include "Common/Rva0026E4A0.h"
#include "Common/Rva262193PtrChaseField.h"
#include "Common/Rva0026219APtrChase32Field.h"
#include "Common/Rva002621A4ByteChase32Field.h"
#include "Common/Rva002621AEFloatChase32Field.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00262045 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00262045 size=50 name=?unLink@W3DDisplayStringManager@@QAEXPAUNode00262045@@@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void DisplayStringManager::unLink(DisplayString *string)
{
	if (string && m_stringList)
	{
		if (string->m_next)
			string->m_next->m_prev = string->m_prev;
		if (string->m_prev)
			string->m_prev->m_next = string->m_next;
		else
			m_stringList = string->m_next;
	}
}
// FUNCTION: BFME2 0x002620AD size=9 name=?get@Rva002620ADIntGetter@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002620ADIntGetter::get() const
{
	return static_cast<int>(m_value);
}
// FUNCTION: BFME2 0x002620B6 size=17 name=?set@Rva002620B6IntFloatField@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva002620B6IntFloatField::set(int value)
{
	m_value = static_cast<float>(value);
}
// FUNCTION: BFME2 0x002620C7 size=13 name=?set@Rva002620C7DwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva002620C7DwordSlot::set(int value)
{
	m_value = value;
}
// FUNCTION: BFME2 0x002620D4 size=7 name=?get@Rva002620D4DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002620D4DwordField::get() const
{
	return m_value;
}
// FUNCTION: BFME2 0x002620DB size=24 name=?get@Rva002620DBIntPairField@@QAEXAAUDisp32IntPair@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva002620DBIntPairField::get(Disp32IntPair &out)
{
	out.first = m_first;
	out.second = m_second;
}
// FUNCTION: BFME2 0x002620F3 size=7 name=?get@Rva002620F3DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002620F3DwordField::get() const
{
	return m_value;
}
// FUNCTION: BFME2 0x002620FA size=4 name=?apply@Rva002620FADwordOrSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva002620FADwordOrSetter::apply()
{
	m_value = -1;
}
// FUNCTION: BFME2 0x002620FE size=9 name=?get@Rva002620FECmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva002620FECmpBoolField::get() const
{
	return m_value != -1;
}
// FUNCTION: BFME2 0x00262107 size=16 name=?set@Rva0016A490@@QAEXPAURva0016A490Node@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0016A490::set(Rva0016A490Node *node)
{
	m_node = node;
	if (node)
	{
		node->m_owner = this;
	}
}
// FUNCTION: BFME2 0x00262117 size=19 name=?get@Rva00262117NullOrZero@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00262117NullOrZero::get() const
{
	if (m_entry && m_entry->m_flag)
	{
		return 0;
	}
	return 1;
}
// FUNCTION: BFME2 0x00262161 size=21 name=?set@Rva0026E4A0@@QAEAAV1@PAV1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Rva0026E4A0 &Rva0026E4A0::set(Rva0026E4A0 *list)
{
	m_list = list;
	m_head = list;
	if (list)
	{
		list->m_prev = this;
	}
	return *this;
}
// FUNCTION: BFME2 0x00262176 size=29 name=?rva00262176@Rva00262176@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool Path::hasPortalAtCurrentNode() const
{
	if (m_path == NULL)
		return false;
	PathNode *node = m_unk0x10;
	if (node == NULL)
		return false;
	return node->m_id != 0x7FFFFFFF;
}

// FUNCTION: BFME2 0x00262193 size=7 name=?get@Rva262193PtrChaseField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva262193PtrChaseField::get() const
{
	return m_target->m_value;
}
// FUNCTION: BFME2 0x0026219A size=10 name=?get@Rva0026219APtrChase32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva0026219APtrChase32Field::get() const
{
	return m_target->m_value;
}
// FUNCTION: BFME2 0x002621A4 size=10 name=?get@Rva002621A4ByteChase32Field@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned char Rva002621A4ByteChase32Field::get() const
{
	return m_target->m_value;
}
// FUNCTION: BFME2 0x002621AE size=10 name=?get@Rva002621AEFloatChase32Field@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float Rva002621AEFloatChase32Field::get() const
{
	return m_target->m_value;
}

