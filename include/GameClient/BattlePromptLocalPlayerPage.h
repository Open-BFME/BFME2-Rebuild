#pragma once

#include "Common/GameType.h"

// The battle whose armies the local player page lists.
struct BattlePromptBattle
{
	char m_unknown00[0x34];
	Int m_battleID;
};

// Forwards an army reordering to the movie clip.
class BattlePromptPlayerPageClip
{
public:
	void forward(Int firstSlot, Int secondSlot);
};

// The battle prompt that owns the local player page.
struct BattlePromptOwner
{
	char m_unknown00[0x8];
	BattlePromptPlayerPageClip m_clip;
	char m_unknown09[0xB];
	BattlePromptBattle *m_battle;
	Int m_regionID;
	Int m_playerIndex;
};

// One army listed on the page and the movie clip slot showing it.
struct BattlePromptArmyEntry
{
	Int m_armyID;
	Int m_slot;
};

enum { MAX_BATTLE_PROMPT_ARMIES = 3 };

class BattlePromptLocalPlayerPage
{
public:
	virtual ~BattlePromptLocalPlayerPage();

	BattlePromptArmyEntry *findEntry(Int armyID);
	void OnSwapButtonLeftClicked(Int index);
	void clearHoveredArmy(Int index);

	BattlePromptOwner *m_owner;
	char m_unknown08[0x2C];
	BattlePromptArmyEntry m_entries[MAX_BATTLE_PROMPT_ARMIES];
	Int m_entryCount;
	Int m_hoveredArmy;
};
