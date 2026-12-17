#pragma once

#include <list>

#include "Common/SubsystemInterface.h"
#include "Common/AsciiString.h"
#include "Common/Coord3D.h"
#include "Common/Region3D.h"

enum CanMakeType;
enum LegalBuildCode;
class Object;
class ObjectSellInfo;
class Xfer;
class Player;
class ThingTemplate;

// One tile of a line build (a wall run): where the piece goes, its angle and template.
// The destructor is out of line elsewhere; it releases the template name.
class Rva004D9A3C
{
public:
	Rva004D9A3C()
	{
		m_position.x = 0.0f;
		m_position.y = 0.0f;
		m_position.z = 0.0f;
		m_angle = 0.0f;
		m_templateName.clear();
		m_index = -1;
		m_flag = false;
	}
	~Rva004D9A3C();

	Coord3D m_position;
	float m_angle;
	bool m_flag;
	AsciiString m_templateName;
	int m_index;
};

// Zero Hour's TileBuildInfo grown into a table: the tiles of a line build, sized by
// GlobalData's MaxLineBuildObjects and allocated on first use.
class Rva0039205C
{
public:
	Rva0039205C()
	{
		m_tilesUsed = 0;
		m_tiles = 0;
		m_unk0x0C = false;
		m_unk0x0D = false;
		m_unk0x04 = 0;
		m_unk0x10 = -1;
		m_unk0x14 = 0;
	}
	~Rva0039205C()
	{
		if (m_tiles)
		{
			delete [] m_tiles;
			m_tiles = 0;
			m_tilesUsed = 0;
		}
	}

	void allocate();
	void reset();
	void setPosition(unsigned int index, const Coord3D *position);
	void setAngle(unsigned int index, float angle);
	void setTemplateName(unsigned int index, const AsciiString &name);
	void setIndex(unsigned int index, int value);
	void setFlag(unsigned int index, bool flag);
	const ThingTemplate *getTemplate(unsigned int index);
	Rva004D9A3C *getTile(unsigned int index);
	float getAngle(unsigned int index);
	bool getFlag(unsigned int index);
	int getIndex(int index);

	unsigned int m_tilesUsed;
	int m_unk0x04;
	Rva004D9A3C *m_tiles;
	bool m_unk0x0C;
	bool m_unk0x0D;
	int m_unk0x10;
	int m_unk0x14;
};

// Passed to checkSampleBuildLocation while iterating the footprint of an area, to decide
// whether the whole location is a legal place to build. Ports straddle the shore, so the
// samples on water and on land are counted and summed apart.
struct SampleBuildData
{
	const ThingTemplate *build;
	Bool requireWaterOrLand;
	Region3D mapRegion;
	Bool terrainRestricted;		// one of the terrain cells prevents building
	Real hiZ;					// highest sample point used
	Real loZ;					// lowest sample point used
	Real waterSamples;
	Real landSamples;
	Coord3D waterSum;
	Coord3D landSum;
	Int playerIndex;
};

// The constructor initializes SubsystemInterface, then the sell list at +0xC.
class BuildAssistant : public SubsystemInterface
{
public:
	BuildAssistant();
	virtual ~BuildAssistant();

	virtual void init();
	virtual void reset();
	virtual void update();

	virtual Object *buildObjectNow(Object *builder, const ThingTemplate *what,
		const Coord3D *position, float angle, Player *owner);
	virtual bool rva00392DC0(Object *, const ThingTemplate *, const Coord3D *,
		Player *, unsigned int, Object **);
	virtual LegalBuildCode isLocationLegalToBuild(const Coord3D *, const ThingTemplate *,
		float, unsigned int, Object *, Player *);
	virtual bool isLocationClearOfObjects(const Coord3D *, const ThingTemplate *,
		float, Object *, unsigned int, Player *, bool);
	virtual bool rva0039361E(const Coord3D *, const ThingTemplate *, float, Object *, Player *);
	virtual void addBibs(const Coord3D *, const ThingTemplate *);
	virtual bool rva0039380F(Rva0039205C *, Object *, const Coord3D *, const Coord3D *, unsigned int);
	virtual bool rva0039321C(Rva0039205C *, Object *, Object *, unsigned int, bool);
	// The native entry returns zero. A caller has not established the return type.
	virtual void vslot22();
	virtual bool rva00391A70(const ThingTemplate *, const Object *);
	virtual CanMakeType canMakeUnit(Object *, const ThingTemplate *, int) const;
	virtual bool isPossibleToMakeUnit(Object *, const ThingTemplate *, int) const;
	virtual void sellObject(Object *);

	// Checks whether the factory's command set offers this template.
	bool offersBuildCommand(const ThingTemplate *builder, const ThingTemplate *whatToBuild);
	bool isRemovableForConstruction(Object *);
	void clearRemovableForConstruction(const ThingTemplate *, const Coord3D *, float);
	bool moveObjectsForConstruction(const ThingTemplate *, const Coord3D *, float, Player *);
	void xferTheSellList(Xfer *xfer);	// 0x003924FE: the list of objects being sold

private:
	// canMakeUnit passes this record through the object visitor.
	struct ProductionCount
	{
		UnsignedInt count;
		const ThingTemplate *unitType;
	};
	friend int countInProduction(Object *, void *);

	_STL::list<ObjectSellInfo *> m_sellList;
	Rva0039205C m_tileInfo;
};

// GameEngine allocates 0x28 bytes before calling the constructor.
typedef char BuildAssistantSizeCheck[sizeof(BuildAssistant) == 0x28 ? 1 : -1];

extern BuildAssistant *TheBuildAssistant;
