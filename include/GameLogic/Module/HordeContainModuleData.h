// The horde's formation and movement configuration extends the transport data.
#pragma once

#include <stddef.h>
#include <list>
#include <set>
#include <vector>
#include "Common/Coord2D.h"
#include "Common/BitFlags.h"
#include "Common/Rva002390CB.h"
#include "GameLogic/Module/TransportContainModuleData.h"

enum LocomotorSetType;

class HordeContainSplitEntry;
class HordeContainUnitSlot;
class HordeMeleeBehaviorFactory;

// One ComboHorde line ("Target:<name> Result:<name> [InitiateVoice:<sound>]"; parseHordeContainComboHorde
// news 0x10 bytes).
class HordeContainComboHorde
{
public:
  AsciiString m_target;           // +0x0 Target
  AsciiString m_result;           // +0x4 Result
  Rva002390CB m_initiateVoice;    // +0x8 InitiateVoice
};
typedef char HordeContainComboHorde_size[(sizeof(HordeContainComboHorde) == 0x10) ? 1 : -1];

// One Position of a RankInfo line (16 bytes): the member's offset in the formation, then the rank and the
// position index of the member it follows ("Leader <rank> <index>"; -1 without a Leader token).
struct HordeContainRankPosition
{
  Coord2D m_pos;        // +0x0
  Int m_leaderRank;     // +0x8
  Int m_leaderIndex;    // +0xC
};

// One RankInfo line of the module data (parseRankInfo news 0x38 bytes and builds it through the constructor, which
// retail keeps out of line). rva00469294 finds the entry whose rank matches, pickRandomRankTemplate hands its unit type
// to ThingFactory::findTemplate, and primary slot 32 applies the two weapon condition sets to the rank's members when
// either token was given.
struct HordeContainRankInfo
{
  HordeContainRankInfo()
  {
    m_rank = 0;
    m_hasWeaponConditions = false;
    m_revokedWeaponCondition.clear();
    m_grantedWeaponCondition.clear();
  }

  Int m_rank;                                   // +0x00 RankNumber
  AsciiString m_unitType;                       // +0x04 UnitType
  _STL::vector<HordeContainRankPosition> m_positions;  // +0x08 Position (one per token)
  WeaponSetFlags m_grantedWeaponCondition;      // +0x14 GrantedWeaponCondition
  WeaponSetFlags m_revokedWeaponCondition;      // +0x24 RevokedWeaponCondition
  Bool m_hasWeaponConditions;                   // +0x34 set by either condition token
};
typedef char HordeContainRankInfo_size[(sizeof(HordeContainRankInfo) == 0x38) ? 1 : -1];

class HordeContainModuleData : public TransportContainModuleData
{
public:
  HordeContainModuleData();
  virtual ~HordeContainModuleData();

  virtual const HordeContainModuleData *getHordeModuleData() const { return this; }
  static void buildFieldParse(MultiIniFieldParse &parse);
  static void parseRankInfo(INI *ini, void *instance, void *store, const void *userData);
  static void parseMeleeBehavior(INI *ini, void *instance, void *store, const void *userData); // 0x004691B7
  static ModuleData *friend_newModuleData(INI *ini);
  HordeContainRankInfo *rva00469294(Int rank) const;

  _STL::vector<HordeContainRankInfo *> RankInfos; // offset=0x18C: the RankInfo lines; 0x00469294 finds the entry whose rank matches, 0x0046AF12 hands its unit type to ThingFactory::findTemplate
  _STL::vector<HordeContainComboHorde *> ComboHordes; // +0x198 ComboHorde
  _STL::vector<HordeContainSplitEntry *> SplitHordes; // offset=0x1A4: the SplitHordes lines (HordeContain interface slot 127, 0x004698BC, tests it for empty); ends at 0x1B0
  AsciiString AlternateFormation; // Name of the alternate formation passed to ThingFactory::findTemplate.
  _STL::list<Int> RanksThatStopAdvance; // +0x1B4 RanksThatStopAdvance
  _STL::set<Int> RanksToReleaseWhenAttacking; // +0x1B8 RanksToReleaseWhenAttacking
  _STL::set<Int> RanksToJustFreeWhenAttacking; // +0x1C4 RanksToJustFreeWhenAttacking
  Coord2D RandomOffset; // +0x1D0 RandomOffset
  bool ThisFormationIsTheMainFormation;
  unsigned char m_unk0x1D9[0x3];
  unsigned int BackUpMinDelayTime;
  unsigned int BackUpMaxDelayTime;
  float BackUpMinDistance;
  float BackUpMaxDistance;
  float BackupPercentage;
  float CowerRadius;
  _STL::vector<AsciiString> LeadersAllowed; // +0x1F4 LeadersAllowed
  Coord2D LeaderPosition; // +0x200 LeaderPosition (the field table parses it with parseCoord3D; the constructor zeroes two floats)
  Int LeaderRank; // +0x208 LeaderRank
  _STL::vector<HordeContainUnitSlot *> BannerCarrierPositions; // +0x20C BannerCarrierPosition
  _STL::vector<AsciiString> BannerCarriersAllowed; // +0x218 BannerCarriersAllowed
  _STL::vector<AsciiString> AttributeModifiers; // offset=0x224 (the strings HordeContain 0x0046981C/0x00469851/0x00469886 hand out)
  bool IsPorcupineFormation;
  unsigned char m_unk0x231[0x3];
  Int ForcedLocomotorSet; // +0x234 ForcedLocomotorSet (parseIndexList over the locomotor set names; default -1)
  bool MachineAllowed;
  unsigned char m_unk0x239[0x3];
  AsciiString MachineType; // +0x23C MachineType
  bool UseSlowHordeMovement;
  unsigned char m_unk0x241[0x3];
  float MeleeAttackLeashDistance;
  Int EvaEventLastMemberDeath; // +0x248 EvaEventLastMemberDeath (Eva::parseEvaEventID; default -1)
  bool RankSplit;
  unsigned char m_unk0x24D[0x3];
  int SplitHordeNumber;
  bool NotComboFormation;
  bool UseMarchingAnims;
  unsigned char m_unk0x256[0x2];
  HordeMeleeBehaviorFactory *MeleeBehavior; // +0x258 MeleeBehavior (parseMeleeBehavior; the HordeContain constructor builds its melee object through it)
  float FrontAngle;
  unsigned int FlankedDelay;
  unsigned int FlankedDuration;
  int MinimumHordeSize;
  float VisionRearOverride;
  float VisionSideOverride;
};

typedef char HordeContainModuleData_rank_infos_offset[(offsetof(HordeContainModuleData, RankInfos) == 0x18C) ? 1 : -1];
typedef char HordeContainModuleData_combo_hordes_offset[(offsetof(HordeContainModuleData, ComboHordes) == 0x198) ? 1 : -1];
typedef char HordeContainModuleData_split_hordes_offset[(offsetof(HordeContainModuleData, SplitHordes) == 0x1A4) ? 1 : -1];
typedef char check_size_HordeContainModuleData[sizeof(HordeContainModuleData)==0x274?1:-1];
typedef char check_HordeContainModuleData_AlternateFormation[offsetof(HordeContainModuleData,AlternateFormation)==0x1B0?1:-1];
typedef char check_HordeContainModuleData_RanksToReleaseWhenAttacking[offsetof(HordeContainModuleData,RanksToReleaseWhenAttacking)==0x1B8?1:-1];
typedef char check_HordeContainModuleData_RandomOffset[offsetof(HordeContainModuleData,RandomOffset)==0x1D0?1:-1];
typedef char check_HordeContainModuleData_ThisFormationIsTheMainFormation[offsetof(HordeContainModuleData,ThisFormationIsTheMainFormation)==0x1D8?1:-1];
typedef char check_HordeContainModuleData_BackUpMinDelayTime[offsetof(HordeContainModuleData,BackUpMinDelayTime)==0x1DC?1:-1];
typedef char check_HordeContainModuleData_BackUpMaxDelayTime[offsetof(HordeContainModuleData,BackUpMaxDelayTime)==0x1E0?1:-1];
typedef char check_HordeContainModuleData_BackUpMinDistance[offsetof(HordeContainModuleData,BackUpMinDistance)==0x1E4?1:-1];
typedef char check_HordeContainModuleData_BackUpMaxDistance[offsetof(HordeContainModuleData,BackUpMaxDistance)==0x1E8?1:-1];
typedef char check_HordeContainModuleData_BackupPercentage[offsetof(HordeContainModuleData,BackupPercentage)==0x1EC?1:-1];
typedef char check_HordeContainModuleData_CowerRadius[offsetof(HordeContainModuleData,CowerRadius)==0x1F0?1:-1];
typedef char check_HordeContainModuleData_LeadersAllowed[offsetof(HordeContainModuleData,LeadersAllowed)==0x1F4?1:-1];
typedef char check_HordeContainModuleData_LeaderPosition[offsetof(HordeContainModuleData,LeaderPosition)==0x200?1:-1];
typedef char check_HordeContainModuleData_BannerCarriersAllowed[offsetof(HordeContainModuleData,BannerCarriersAllowed)==0x218?1:-1];
typedef char check_HordeContainModuleData_AttributeModifiers[offsetof(HordeContainModuleData,AttributeModifiers)==0x224?1:-1];
typedef char check_HordeContainModuleData_IsPorcupineFormation[offsetof(HordeContainModuleData,IsPorcupineFormation)==0x230?1:-1];
typedef char check_HordeContainModuleData_ForcedLocomotorSet[offsetof(HordeContainModuleData,ForcedLocomotorSet)==0x234?1:-1];
typedef char check_HordeContainModuleData_MachineAllowed[offsetof(HordeContainModuleData,MachineAllowed)==0x238?1:-1];
typedef char check_HordeContainModuleData_MachineType[offsetof(HordeContainModuleData,MachineType)==0x23C?1:-1];
typedef char check_HordeContainModuleData_UseSlowHordeMovement[offsetof(HordeContainModuleData,UseSlowHordeMovement)==0x240?1:-1];
typedef char check_HordeContainModuleData_MeleeAttackLeashDistance[offsetof(HordeContainModuleData,MeleeAttackLeashDistance)==0x244?1:-1];
typedef char check_HordeContainModuleData_RankSplit[offsetof(HordeContainModuleData,RankSplit)==0x24C?1:-1];
typedef char check_HordeContainModuleData_SplitHordeNumber[offsetof(HordeContainModuleData,SplitHordeNumber)==0x250?1:-1];
typedef char check_HordeContainModuleData_NotComboFormation[offsetof(HordeContainModuleData,NotComboFormation)==0x254?1:-1];
typedef char check_HordeContainModuleData_UseMarchingAnims[offsetof(HordeContainModuleData,UseMarchingAnims)==0x255?1:-1];
typedef char check_HordeContainModuleData_FrontAngle[offsetof(HordeContainModuleData,FrontAngle)==0x25C?1:-1];
typedef char check_HordeContainModuleData_FlankedDelay[offsetof(HordeContainModuleData,FlankedDelay)==0x260?1:-1];
typedef char check_HordeContainModuleData_FlankedDuration[offsetof(HordeContainModuleData,FlankedDuration)==0x264?1:-1];
typedef char check_HordeContainModuleData_MinimumHordeSize[offsetof(HordeContainModuleData,MinimumHordeSize)==0x268?1:-1];
typedef char check_HordeContainModuleData_VisionRearOverride[offsetof(HordeContainModuleData,VisionRearOverride)==0x26C?1:-1];
typedef char check_HordeContainModuleData_VisionSideOverride[offsetof(HordeContainModuleData,VisionSideOverride)==0x270?1:-1];
