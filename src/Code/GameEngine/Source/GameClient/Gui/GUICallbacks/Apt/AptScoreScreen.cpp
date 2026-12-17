// cl: /O1 /D_BFME_RETAIL_TREE_INSERT_LAYOUT /D_STLP_USE_MALLOC /D_STLP_USE_STATIC_LIB /D_STLP_BFME_COPY_TRIVIAL_EXTERN /D_STLP_NO_EXCEPTIONS
// stlport46
#include <stdio.h>
#include <string.h>
#include <vector>
#include "GameClient/AptScoreScreen.h"
#include "GameClient/Shell.h"
#include "GameClient/GadgetTextEntry.h"
#include "Common/AsciiString.h"
#include "GameClient/AptPlayer.h"
#include "GameClient/GameWindowManager.h"
#include "GameLogic/LivingWorldLogic.h"
#include "GameClient/GadgetListBox.h"
#include "Common/UnicodeString.h"
#include "Common/GameMemory.h"
#include "Common/MessageStream.h"
#include "GameClient/GameWindowTransitionsHandler.h"
#include "GameClient/AptCampaignReview.h"
#include "GameClient/AptTimeLine.h"
#include "Common/Rva0051C05CDwordField.h"
#include "Common/GlobalData.h"
#include "GameClient/GameText.h"
extern int g_00DD16C4;
void Rva0051BF47Run(void);
extern LivingWorldLogic *TheLivingWorldLogic;
extern AptScoreScreen *g_00E04914;
// FUNCTION: BFME2 0x0051BF2D size=26 name=?rva0051BF2D@Rva0051BF2D@@QAEXXZ evidence=?:placeholder tier=A
void AptScoreScreen::rva0051BF2D()
{
	if (m_flag284)
		m_step = 3;
	else
		m_flag284 = true;
}

// FUNCTION: BFME2 0x0051BF47 size=46 name=?Rva0051BF47Run@@YAXXZ evidence=?:placeholder tier=A
void Rva0051BF47Run(void)
{
	if (g_00E04914 != 0)
	{
		TheShell->setClearBackground(true);
		g_bfmeAptWindowManager->enable();
		g_bfmeAptWindowManager->update();
		AptTimeLine::rva0051ED7E();
	}
}

// FUNCTION: BFME2 0x0051BF75 size=38 name=?OnInitialized@AptScoreScreen@@QAEXPBD@Z evidence=N:ledger tier=A
void AptScoreScreen::OnInitialized(const char *)
{
	if (m_step != 3)
	{
		TheWindowManager->winSetFocus(this);
		m_step = 1;
	}
}

// FUNCTION: BFME2 0x0051BF9B size=14 name=?Timeline@AptScoreScreen@@QAEXPBD@Z evidence=N:ledger tier=A
void AptScoreScreen::Timeline(const char *)
{
	g_bfmeAptWindowManager->enable();
}

// FUNCTION: BFME2 0x0051BFA9 size=13 name=?RestartGame@AptScoreScreen@@QAEXPBD@Z evidence=N:ledger tier=A
void AptScoreScreen::RestartGame(const char *)
{
	m_step = 3;
}

// FUNCTION: BFME2 0x0051BFB6 size=28 name=?Continue@AptScoreScreen@@QAEXPBD@Z evidence=N:ledger tier=A
void AptScoreScreen::Continue(const char *)
{
	TheLivingWorldLogic->rva002B3740();
	m_step = 3;
}

// FUNCTION: BFME2 0x0051BFD2 size=34 name=?RenameCancel@AptScoreScreen@@QAEXPBD@Z evidence=N:ledger tier=A
void AptScoreScreen::RenameCancel(const char *)
{
	m_renamedUnit = 0;
	m_x2AC = -1;
	if (m_unitsList != 0)
		m_unitsList->winEnable(true);
}

// FUNCTION: BFME2 0x0051BFF4 size=86 name=?objectiveChecked@AptScoreScreen@@QAEXHPAD_N@Z evidence=N:ledger tier=A
void AptScoreScreen::objectiveChecked(int index, char *result, bool skip)
{
	if (skip)
		return;
	strcpy(result, "0");
	AptScoreObjectives *objectives = m_data;
	if (objectives && index >= 0 && index < objectives->m_count && index < 8)
		sprintf(result, "%d", objectives->m_checked[index] != 0);
}

// FUNCTION: BFME2 0x0051C04A size=18 name=??MRva0051C04AElement@@QBE_NABU0@@Z evidence=N:ledger tier=A
bool ScoreSortElement::operator<(const ScoreSortElement &other) const
{
	return m_key < other.m_key;
}

// FUNCTION: BFME2 0x0051C05C size=7 name=?get@Rva0051C05CDwordField@@QBEHXZ evidence=?:placeholder tier=A
int Rva0051C05CDwordField::get() const
{
	return m_value;
}

// FUNCTION: BFME2 0x0051C139 size=69 name=?rva0051C139@Rva0051CBC6@@QAEHXZ evidence=?:placeholder tier=A
int AptScoreScreen::rva0051C139()
{
	switch (m_step)
	{
	case 1:
		TheTransitionHandler->reset();
		break;
	case 3:
		Rva0051BF47Run();
		break;
	case 4:
		TheMessageStream->appendMessage((GameMessage::Type)0x1d);
		AptCampaignReview::OpenScreen();
		break;
	default:
		return 1;
	}
	m_step = 0;
	return 1;
}

// FUNCTION: BFME2 0x0051C17E size=195 name=?OnButtonRenameAccept@AptScoreScreen@@QAEXH@Z evidence=N:ledger tier=A
void AptScoreScreen::OnButtonRenameAccept(int)
{
	if (m_renamedUnit != 0)
	{
		UnicodeString name = GadgetTextEntryGetText(m_renameEntry);
		m_renamedUnit->m_name = name;
		if (m_unitsList != 0)
		{
			m_unitsList->winEnable(true);
			if (m_x2AC >= 0)
				GadgetListBoxAddEntryText(m_unitsList, name, g_00DD16C4, m_x2AC, 1, true);
		}
		m_renamedUnit = 0;
		m_x2AC = -1;
		if (m_unitsList != 0)
			m_unitsList->winEnable(true);
	}
}

// FUNCTION: BFME2 0x0051C241 size=161 name=?PreCollectGameData@AptScoreScreen@@SAXPAURva0051C0E7@@@Z evidence=N:ledger tier=A

// FUNCTION: BFME2 0x0051C2E2 size=201 name=?rva0051C2E2@Rva0051C2E2@@QAEXPAHABVAsciiString@@H@Z evidence=?:placeholder tier=A
void AptScoreScreen::setRegionBonusText(int *row, const AsciiString &label, int bonus)
{
	AsciiString key;
	key.format("APT:ScoreRegionBonus%d", *row);
	if (bonus > 0)
	{
		UnicodeString text;
		text.format(TheGameText->fetchPtr(label), bonus);
		g_bfmeAptWindowManager->bfmeSetText(key, text, false);
		++*row;
	}
	else if (bonus < 0)
	{
		g_bfmeAptWindowManager->bfmeSetText(key, UnicodeString(L" "), false);
		++*row;
	}
}

// FUNCTION: BFME2 0x0051C452 size=890 name=?OnSystemMsg@AptScoreScreen@@QAEHHII@Z evidence=N:ledger tier=A

// FUNCTION: BFME2 0x0051C7CC size=124 name=?InitGadgets@AptScoreScreen@@QAEXPBDPAXPAVGameWindow@@@Z evidence=N:ledger tier=A
void AptScoreScreen::InitGadgets(const char *name, void *argument, GameWindow *window)
{
	if (!window)
		return;
	if (strcmp(name, "PersistentUnitsListBox") == 0)
	{
		m_unitsList = window;
		unsigned char *data = (unsigned char *)window->winGetUserData();
		data[0x12] = 1;
		window->winSetUserData(data);
	}
	else if (strcmp(name, "RenameUnitsTextEntry") == 0)
	{
		m_renameEntry = window;
		GadgetTextEntrySetText(window, UnicodeString::TheEmptyString);
		GadgetTextEntrySetMaxChars(window, 20);
	}
}

// FUNCTION: BFME2 0x0051C992 size=124 name=?heroVetUpgrade@AptScoreScreen@@QAEXHPAD_N@Z evidence=N:ledger tier=A
void AptScoreScreen::heroVetUpgrade(int index, char *result, bool skip)
{
	if (skip)
		return;
	strcpy(result, "0");
	if (index >= 0 && (unsigned int)index < m_heroUpgrades.size() && index < 12)
		sprintf(result, "%d", m_heroUpgrades[index] ? 1 : 0);
}

// FUNCTION: BFME2 0x0051CBC6 size=188 name=??1AptScoreScreen@@UAE@XZ evidence=N:ledger tier=A
extern Shell *TheShell;

namespace _STL
{
template <> _Bvector_base<allocator<bool> >::~_Bvector_base()
{
	if (_M_start._M_p)
		freeBlock(_M_start._M_p);
}
}

void _bfme_closeAptScreen(const AsciiString &name);

AptScoreScreen::~AptScoreScreen()
{
	_bfme_closeAptScreen(AsciiString("AptScoreScreen::~AptScoreScreen"));
	if (m_mode == 0 && TheShell != 0)
		TheShell->rva0035BF4C(false);
	g_00E04914 = 0;
}

// FUNCTION: BFME2 0x0051CC8D size=249 name=?Rva0051CC8DFormat@@YG?AVAsciiString@@V1@@Z evidence=?:placeholder tier=A

// FUNCTION: BFME2 0x0051CE72 size=407 name=?Externs@AptScoreScreen@@QAEXHPAD_N@Z evidence=N:ledger tier=A
void AptScoreScreen::Externs(int query, char *value, bool set)
{
	if (!set)
	{
		value[0] = '0';
		value[1] = 0;
	}
	if (query == 0)
	{
		if (!set) sprintf(value, "%d", m_mode == 1);
	}
	else if (query == 1)
	{
		if (!set) sprintf(value, "%d", m_mode == 0);
	}
	else if (query == 2)
	{
		if (!set) sprintf(value, "%d", m_heroUpgrades.size());
	}
	else if (query == 3)
	{
		if (!set && m_data) strcpy(value, m_data->m_faction.str());
	}
	else if (query == 4)
	{
		if (!set && m_data) sprintf(value, "%d", m_data->m_count);
	}
	else if (query == 5)
	{
		if (!set) sprintf(value, "%d", TheWritableGlobalData->m_scoreKeeperObjectivesCompletedMultiplier);
	}
	else if (query == 6)
	{
		if (set) m_x2B0.set(value);
		else
		{
			const AsciiString &formatted = formatNumber(m_x2B0);
			if (formatted.getLength() >= 255) return;
			strcpy(value, formatted.str());
		}
	}
}

// FUNCTION: BFME2 0x0051D009 size=107 name=?rva0051D009@Rva0051D009@@QAE?AVAsciiString@@H@Z evidence=?:placeholder tier=A
AsciiString AptScoreScreen::formatInteger(int value)
{
	AsciiString text;
	text.format("%d", value);
	return formatNumber(text);
}

// FUNCTION: BFME2 0x0051D1E6 size=1184 name=??0AptScoreScreen@@QAE@PAX@Z evidence=N:ledger tier=A

// FUNCTION: BFME2 0x0051D772 size=6 name=?Rva0051D772Get@@YAHXZ evidence=?:placeholder tier=A
int Rva0051D772Get(void)
{
	return 0x6D210D;
}

// FUNCTION: BFME2 0x0051DA24 size=1049 name=?PopulatePersistentUnitsListbox@AptScoreScreen@@QAE_NXZ evidence=N:ledger tier=A

// FUNCTION: BFME2 0x0051DE3D size=1061 name=?CollectGameData@AptScoreScreen@@QAEXXZ evidence=N:ledger tier=A

// FUNCTION: BFME2 0x0051E262 size=85 name=?OpenScreen@AptScoreScreen@@SA_NHH@Z evidence=N:ledger tier=A
bool AptScoreScreen::OpenScreen(int mode, AptScoreObjectives *objectives)
{
	if (g_00E04914 == 0)
	{
		TheShell->push(AsciiString("ScoreScreen.apt"));
		g_00E04914->m_mode = mode;
		g_00E04914->m_data = objectives;
		g_00E04914->CollectGameData();
	}
	return true;
}

