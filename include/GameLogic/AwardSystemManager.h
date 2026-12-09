// The award system subsystem: loads "Data\INI\AwardSystem.ini". Retail's constructor stores the instance in a
// global that init tests; the object is 0x24 bytes (SubsystemInterface plus two vectors at +0x0C and +0x18).
#pragma once
#ifndef BFME2_AWARDSYSTEMMANAGER_H
#define BFME2_AWARDSYSTEMMANAGER_H

#include "Common/GameType.h"
#include "Common/SubsystemInterface.h"

class AwardSystemManager : public SubsystemInterface
{
public:
	AwardSystemManager();
	virtual ~AwardSystemManager();
	virtual void init();
	virtual void reset();
	virtual void update();

private:
	UnsignedByte m_unk0x0C[0x24 - 0x0C];	// two vectors (+0x0C, +0x18), built by the constructor
	static AwardSystemManager *s_instance;
};

extern AwardSystemManager *TheAwardSystem;	// the manager the "AwardSystem" block parses into

#endif
