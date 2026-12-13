// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002A71B1 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Command.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/Object.h"

// FUNCTION: BFME2 0x002A71B1 size=11 name=?rva002A71B1@Rva002A71B1@@QBEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002A71BC size=461 name=?Init@Command@@QAEXH_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002A7389 size=6 name=?getCommandPointsInUse@Command@@QAEHH@Z evidence=X:map request (link a1a88198eb) tier=B hypothesis:mm1-gap-unit
Int Command::getCommandPointsInUse(Int unused)
{
	return m_pointsInUse;
}

// FUNCTION: BFME2 0x002A738F size=21 name=?set@Command@@QAEXHH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void Command::set(Int total, Int max)
{
	m_commandPointsTotal = total;
	m_commandPointsMax = max;
	m_unk0x2C = true;
}

// FUNCTION: BFME2 0x002A73A4 size=10 name=?rva002A73A4@Command@@QAEXH@Z evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
void Command::rva002A73A4(Int points)
{
	m_commandPointBonus += points;
}

// FUNCTION: BFME2 0x002A73AE size=10 name=?rva002A73AE@Command@@QAEXH@Z evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
void Command::rva002A73AE(Int points)
{
	m_commandPointBonus -= points;
}

// FUNCTION: BFME2 0x002A7461 size=98 name=?rva002A7461@Command@@QAEHXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002A74C3 size=61 name=?Rva002A74C3Get@@YGHPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int __stdcall Rva002A74C3Get(Object *obj)
{
	Int points = obj->getTemplate()->m_commandPointBonus;
	Real bonus = 0.0f;
	if (obj->rva0028C149(0x18, &bonus, 0))
		points = (Int)((Real)points + bonus);
	return points;
}

// FUNCTION: BFME2 0x002A7500 size=19 name=?rva002A7500@Command@@QAEXPAX@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void Command::addObjectBonusPoints(Object *obj)
{
	m_commandPointBonus += Rva002A74C3Get(obj);
}

// FUNCTION: BFME2 0x002A7513 size=19 name=?rva002A7513@Command@@QAEXPAX@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void Command::removeObjectBonusPoints(Object *obj)
{
	m_commandPointBonus -= Rva002A74C3Get(obj);
}
// FUNCTION: BFME2 0x002A752F size=25 name=?Rva002A752FDestroy@@YAXPAVRva002A73B8@@0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
