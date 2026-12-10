// The award system subsystem: loads "Data\INI\AwardSystem.ini". Retail's constructor stores the instance in a
// global that init tests; the object is 0x24 bytes (SubsystemInterface plus two vectors at +0x0C and +0x18).
#pragma once
#ifndef BFME2_AWARDSYSTEMMANAGER_H
#define BFME2_AWARDSYSTEMMANAGER_H

#include "Common/GameType.h"
#include "GameLogic/AwardSystem.h"
#include "Common/SubsystemInterface.h"

class AwardSystemManager : public SubsystemInterface
{
public:
	AwardSystemManager();
	virtual ~AwardSystemManager();
	virtual void init();
	virtual void reset();
	virtual void update();
	Int getAwardCount() const;
	ObjectAward *getAward(UnsignedInt index);
	Int getThingStatCount() const;
	ThingStat *getThingStat(UnsignedInt index);

private:
	std::vector<ObjectAward> m_awards;
	std::vector<ThingStat> m_thingStats;
	static AwardSystemManager *s_instance;
};

extern AwardSystemManager *TheAwardSystem;	// the manager the "AwardSystem" block parses into

#endif
