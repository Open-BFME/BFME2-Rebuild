#pragma once

#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/Vector.h"
#include "GameLogic/LivingWorldScenario.h"

class LWPlayerDef;
class Rva003F9258Data;
class Rva0056616B;
class INI;

class LivingWorldCampaign : public Snapshot
{
    friend class LivingWorldCampaignManager; // looks campaigns up by m_name
    friend class LivingWorldLogic;	// getStartingMoney 0x002B47B1 and rva002B479F read the RTS starting cash
public:
    explicit LivingWorldCampaign(const AsciiString &name);
    virtual ~LivingWorldCampaign();

    void CreatePlayers();
    Int AdjustStartingPositionForScenario(Int position);
    void AddPlayer(const LWPlayerDef &player);
    void AddAct(const Rva0056616B &act);
    static void ParseLivingWorldCampaignBlock(INI *ini);
    virtual const char *GetSnapshotName() const;
    virtual void xfer(Xfer *xfer); // public in retail: the ledger spells it UAE

protected:
    virtual void loadPostProcess() {} // slot 1, native 0x000B3FD0

private:
    AsciiString m_name;
    Int m_unk0x08;
    _STL::vector<Rva0056616B> m_acts;
    Int m_initialActIndex;
public:
    LivingWorldScenario::Scenario *m_scenario;
private:
    Rva003F9258Data *m_tutorial;
    _STL::vector<LWPlayerDef> m_players;
    AsciiString m_localPlayer;
    AsciiString m_scriptHolder;
    Int m_secondsPerReinforcement;
    UnsignedInt m_startingCashRTS;
    UnsignedInt m_startingCashRTSWithFort;
    Real m_initialRevivalCostMultiplier;
    Real m_initialRevivalTimeMultiplier;
    Bool m_isScriptedCampaign;
    Bool m_isEvilCampaign;
    Bool m_forceAdvanceTurnPhase;
};

typedef char LivingWorldCampaignSize[(sizeof(LivingWorldCampaign) == 0x50) ? 1 : -1];
