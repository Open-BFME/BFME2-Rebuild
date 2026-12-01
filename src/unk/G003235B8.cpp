// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003235B8 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GadgetComboBox.h"
#include "GameClient/GadgetListBox.h"
#include "GameClient/GameWindow.h"

// The drop-down list box of an image combo box, or NULL without user data.
static inline GameWindow *getListBox(GameWindow *comboBox)
{
	ImageComboBoxData *data = static_cast<ImageComboBoxData *>(comboBox->winGetUserData());
	if (data == NULL)
		return NULL;
	return data->m_listBox;
}

// FUNCTION: BFME2 0x003235B8 size=97 name=?rva003235B8@Region2D@@QAEHPBVImage@@HHH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00323619 size=41 name=?rva00323619@Region2D@@QAEXH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00323642 size=21 name=?rva00323642@Region2D@@QAEXXZ evidence=X:proven (caller-this+position+fit) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00323657 size=29 name=?bfmeGo925D@Region2D@@QAEXPAX@Z evidence=X:proven (caller-this+position+fit) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00323674 size=44 name=?rva00323674@Region2D@@QBEHXZ evidence=X:proven (caller-this+position+fit) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003236A0 size=36 name=?rva003236A0@Region2D@@QAEXHH@Z evidence=X:proven (caller-this+position+fit) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003236C4 size=36 name=?rva003236C4@Region2D@@QAEHH@Z evidence=X:proven (caller-this+position+fit) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003236E8 size=24 name=?rva003236E8@Region2D@@QAEHXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00323700 size=54 name=?rva00323700@Rva00323700@@QAEHI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00323700::rva00323700(unsigned int column)
{
	GameWindow *listBox = getListBox(m_comboBox);
	if (listBox == NULL)
		return 0;
	GadgetListBoxData *list = static_cast<GadgetListBoxData *>(listBox->winGetUserData());
	if (list == NULL)
		return 0;
	if (column >= (unsigned int)list->m_numColumns)
		return 0;
	return list->m_columnWidths[column];
}

// FUNCTION: BFME2 0x00323736 size=308 name=?rva00323736@MpGameSetupComboRef@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0032386A size=497 name=?GadgetImageComboBoxInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00323A5B size=811 name=?GadgetImageComboBoxSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
