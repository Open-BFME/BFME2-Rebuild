#pragma once

#include "GameLogic/SkirmishAI/AIBuildableStructure.h"

class Player;

class Rva00573B23 : public AIBuildableStructure
{
public:
	Rva00573B23();
	virtual ~Rva00573B23();
	virtual Coord3D getLocation() const;
	virtual Bool vslot14() const;
	virtual Bool vslot15(Player *player);
	virtual Int vslot16(Player *player);
	virtual Real vslot17() const;

	AsciiString m_structureName;
	Coord3D m_position;
	Real m_angle;
};
typedef char BuildableStructureRequestSize[(sizeof(Rva00573B23) == 0x40) ? 1 : -1];
