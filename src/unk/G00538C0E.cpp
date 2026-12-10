// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00538C0E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/BfmeQuickMatchScreenBase.h"
#include "GameClient/WindowLayoutInfo.h"
#include "GameLogic/LivingWorldArmyPath.h"
#include "GameLogic/LivingWorldLogic.h"
#include "GameLogic/LivingWorldRegion.h"
#include "GameLogic/LivingWorldRegionManager.h"

extern LivingWorldLogic *TheLivingWorldLogic;

// FUNCTION: BFME2 0x00538C0E size=81 name=??0BfmeQuickMatchScreenBase@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
BfmeQuickMatchScreenBase::BfmeQuickMatchScreenBase()
{
	m_filename.set("EmptyLayout");
	m_windowList = NULL;
	m_windowTail = NULL;
	m_windowCount = 0;
	m_hidden = false;
	m_init = NULL;
	m_update = NULL;
	m_shutdown = NULL;
}
// FUNCTION: BFME2 0x00538C6D size=71 name=?bfmeAttach@BfmeQuickMatchScreenBase@@AAEXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void BfmeQuickMatchScreenBase::bfmeAttach(void *data)
{
	WindowLayoutInfo *info = static_cast<WindowLayoutInfo *>(data);
	m_init = info->m_init;
	m_update = info->m_update;
	m_shutdown = info->m_shutdown;
	for (_STL::list<GameWindow *>::iterator it = info->m_windowList.begin(); !(it == info->m_windowList.end()); ++it)
		addWindow(*it);
	m_filename = info->m_filename;
}
// FUNCTION: BFME2 0x00538CEF size=40 name=?rva00538CEF@Rva00538CEF@@QAEPAVRva0020E89C@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
LivingWorldRegion *Rva00538CEF::rva00538CEF()
{
	if (!m_nodes.empty())
	{
		if (TheLivingWorldLogic != NULL)
		{
			LivingWorldRegionManager *manager = TheLivingWorldLogic->m_regionManager;
			if (manager != NULL)
				return manager->rva0020EAF6(m_nodes.back().m_regionID);
		}
	}
	return NULL;
}
// FUNCTION: BFME2 0x00538D17 size=36 name=?rva00538D17@Rva00538CEF@@QAE_NPAURva00538CEFPair@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva00538CEF::rva00538D17(Rva00538CEFPair *position)
{
	if (m_nodes.size() > 0)
	{
		*position = m_nodes.back().m_position;
		return true;
	}
	return false;
}
// FUNCTION: BFME2 0x00538D3B size=134 name=?rva00538D3B@Rva00538CEF@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00538DC1 size=41 name=?rva00538DC1@Rva00538CEF@@QAEXPBURva00538CEFPair@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00538CEF::rva00538DC1(const Rva00538CEFPair *position, int arg)
{
	if (m_nodes.size() > 0)
	{
		m_nodes.back().m_position = *position;
		rva00538D3B(arg);
	}
}
