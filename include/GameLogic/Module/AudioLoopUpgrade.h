// AudioLoopUpgrade.h: the AudioLoopUpgrade module. SIZE 0x30 (ModuleFactory operator new).
// Bases in constructor order: UpdateModule (+0x0, its UpdateModuleInterface at +0x10), UpgradeMux (+0x20) and
// DieModuleInterface (+0x28); the looping sound's handle follows at +0x2C.
#pragma once
#ifndef BFME2_AUDIO_LOOP_UPGRADE_H
#define BFME2_AUDIO_LOOP_UPGRADE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/UpdateModule.h"
#include "GameLogic/Module/UpgradeModule.h"
#include "GameLogic/Module/DieModuleInterface.h"
#include "Common/GameAudio.h"
#include "GameLogic/Module/AudioLoopUpgradeModuleData.h"

class Thing;
class ModuleData;
class Xfer;

// UpdateModule ends at 0x20; UpgradeMux follows it.
typedef char AudioLoopUpgrade_base_size[(sizeof(UpdateModule) == 0x20) ? 1 : -1];

class AudioLoopUpgrade : public UpdateModule, public UpgradeMux, public DieModuleInterface
{
public:
	virtual DieModuleInterface *getDie() { return this; }
	virtual UpgradeModuleInterface *getUpgrade() { return this; }
	AudioLoopUpgrade(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
const char *name() const;
	virtual NameKeyType getModuleNameKey() const;
	virtual UpdateSleepTime update();		// UpdateModuleInterface slot 0 (pure in UpdateModule)
	virtual DisabledMaskType getDisabledTypesToProcess() const;
	virtual const char *GetSnapshotName() const;
	virtual void onDie(const DamageInfo *damageInfo);	// DieModuleInterface slot 0 at +0x28

protected:
	virtual ~AudioLoopUpgrade();
	virtual void loadPostProcess();
	virtual void xfer(Xfer *xfer);

	// UpgradeMux (table at +0x20)
	virtual void upgradeRemovalImplementation();
	virtual void upgradeImplementation();
	virtual void getUpgradeActivationMasks(UpgradeMaskType &activation, UpgradeMaskType &conflicting) const;
	virtual void performUpgradeFX();
	virtual Bool requiresAllActivationUpgrades() const;
	virtual Bool requiresAllConflictingUpgrades() const;
	virtual void processUpgradeRemoval() { getData()->m_upgradeMuxData.muxDataProcessUpgradeRemoval(getObject()); }

	const AudioLoopUpgradeModuleData *getData() const { return static_cast<const AudioLoopUpgradeModuleData *>(m_moduleData); }

public:
	AudioHandle m_soundHandle;		// +0x2C; the looping sound update removes
};
// SIZE 0x30
typedef char AudioLoopUpgrade_size[(sizeof(AudioLoopUpgrade) == 0x30) ? 1 : -1];
typedef char AudioLoopUpgrade_off_m_soundHandle[(offsetof(AudioLoopUpgrade, m_soundHandle) == 0x2C) ? 1 : -1];

#endif
