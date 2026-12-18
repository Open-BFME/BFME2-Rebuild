// TerrainLogic.h: the logic-side terrain subsystem (TheTerrainLogic, VA 0x00DFEC50). SIZE 0x191C.
// Target facts (code RVAs, tables VAs):
//  - Bases, from the ctor 0x00283FAA: Snapshot +0x00, SubsystemInterface +0x04
//    (SubsystemInterface() on this+4), AreaSetObserver<StandingWaterArea> +0x10
//    and AreaSetObserver<RiverArea> +0x14 (both get the observers' shared table
//    0x00BC6F34, then TerrainLogic's 0x00BC5848 / 0x00BC5838); primary table
//    0x00BFB2C8 (51 slots), SubsystemInterface table 0x00BFB28C.
//  - Which observer is which: the ctor appends this+0x10 to the set at +0x54 and
//    this+0x14 to the set at +0x58. In WorldBuilder the override for the first
//    calls AreaSet<StandingWaterArea>::getID and the one for the second
//    AreaSet<RiverArea>::getID; both insert into AreaSet<WaterArea> (+0x50 in
//    the game), and the river one offsets its ids by 0x3FFFFFFF in both builds.
//  - Size 0x191C: W3DTerrainLogic (allocated 0x1924 by
//    W3DGameLogic::createTerrainLogic 0x00041FCF) adds +0x191C and +0x1920.
//  - Primary slots 4..50 are declared, in order (21..50 from the table at
//    0x00BFB2C8 and the map's names for its targets). Names: TerrainLogic's map rows;
//    W3DTerrainLogic's overrides for the __purecall slots (table 0x00BC5890),
//    some of them still the map's address names; Zero Hour's TerrainLogic for
//    17..19, whose W3D signatures match getSourceFilename, alignOnTerrain and
//    isUnderwater. Slots 21..50 are not declared yet: 21..24 are unnamed cell
//    queries; WorldBuilder names slot 30 getWaterHeight, 32
//    changeWaterHeightOverTime and 37 getFirstWaypointOnPath (the map's
//    getWaypointByPath), and slot 33 returns Waypoint::getFirst().
#pragma once
#ifndef BFME2_TERRAINLOGIC_H
#define BFME2_TERRAINLOGIC_H

#include <stddef.h>
#include <map>
#include <vector>
#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"
#include "GameLogic/Map/AreaSet.h"
#include "Common/Coord3D.h"

class ChunkInputStream;
class DataChunkInput;
struct DataChunkInfo;
class Bridge;
class BridgeInfo;
class Dict;
class GeometryInfo;
class PolygonTrigger;
class Vector3;
class Waypoint;
class WaterHandle;
class Matrix3D;
class ThingTemplate;
class Object;
class ThingTemplate;
class Xfer;
class RiverArea;
class StandingWaterArea;
class StandingWaveArea;
class WaterArea;
class WaterWaveArea;
class MapObject;
class Coord3D;
struct Region3D;
enum PathfindLayerEnum;

// A tree the terrain logic tracks, in the vector at +0x578. Its reset clears the position,
// the id and the words after it, sets +0x28 to 1 and sets both flags at +0x2C.
class Rva0027D098
{
public:
	void rva0027D098();			// the reset
	void markTreeFlag();		// sets m_unk0x18 if not already set

	Coord3D m_pos;				// +0x00
	UnsignedInt m_id;			// +0x0C, 0 while the record is unused
	Int m_unk0x10;				// +0x10
	const ThingTemplate *m_template;	// +0x14
	Bool m_unk0x18;				// +0x18
	Coord3D m_unk0x1C;			// +0x1C
	Int m_unk0x28;				// +0x28
	Bool m_unk0x2C;				// +0x2C
	Bool m_unk0x2D;				// +0x2D
	Short m_next;				// +0x2E, the next record in the same partition cell, -1 at the end
};

// The object at TerrainLogic +0x584; rva00283CE7 passes it the tree it removes.
class Rva00283CB3
{
public:
	void rva00283CB3(Rva0027D098 *tree);
};

// The two places on a bridge that can be attacked (Zero Hour's name).
struct TBridgeAttackInfo
{
	Coord3D attackPoint1;
	Coord3D attackPoint2;
};

// What TerrainLogic::rva0027F108 hands back: the address of a Coord3D in terrain storage, in an integer return.
union TerrainPointResult
{
	int raw;
	const Coord3D *coord;
};

class TerrainLogic : public Snapshot, public SubsystemInterface,
	public AreaSetObserver<StandingWaterArea>, public AreaSetObserver<RiverArea>
{
public:
	TerrainLogic();												// 0x00283FAA
	virtual ~TerrainLogic();									// 0x0028418A

	virtual Bool loadMap(const AsciiString &filename, ChunkInputStream *stream, Bool a, Bool b);	// slot 4, 0x00282BBB
	virtual void newMap(Bool saveGame);							// slot 5, 0x00284290
	virtual Real getGroundHeight(Real x, Real y, Coord3D *normal = 0) const;	// slot 6, 0x0027CE9A
	virtual Real getLayerHeight(Real x, Real y, PathfindLayerEnum layer, Coord3D *normal = 0, Bool clip = true) const;	// slot 7, 0x0027CEBC
	virtual void activeBoundaryExtent(Region3D *extent) const = 0;		// slot 8
	virtual void largestBoundaryExtent(Region3D *extent) const = 0;		// slot 9
	virtual void getExtentIncludingBorder(Region3D *extent) const = 0;	// slot 10
	virtual Real rva00062E4F() = 0;								// slot 11 (W3D 0x00062E4F)
	virtual void getMaximumPathfindExtent(Region3D *extent) const = 0;	// slot 12
	virtual Coord3D findClosestEdgePoint(const Coord3D *closestTo) const;	// slot 13, 0x0027D5E0 (Zero Hour name; OCLUpdate::update 0x0049B483 passes a result pointer and copies the Coord3D it returns)
	virtual Coord3D findFarthestEdgePoint(const Coord3D *farthestFrom) const;	// slot 14, 0x0027D6DF (Zero Hour name; same shape)
	virtual Bool isClearLineOfSight(const Coord3D &pos, const Coord3D &posOther) const = 0;	// slot 15
	virtual Real getHighestHeight(const Coord3D *start, const Coord3D *end) const = 0;	// slot 16, flight-path control points
	virtual AsciiString getSourceFilename();					// slot 17, 0x00062E72 (folded)
	virtual PathfindLayerEnum alignOnTerrain(Real angle, const Coord3D &pos, Bool stickToGround, Matrix3D &mtx);	// slot 18, 0x002811DD
	virtual Bool isUnderwater(Real x, Real y, Real *waterZ, Real *terrainZ, Bool *flag);	// slot 19, 0x0027D77D
	virtual Bool isCliffCell(Real x, Real y) const { return false; }	// slot 20, the shared `xor al,al; ret 8`
	// Slots 21..24: per-cell queries TerrainLogic answers with the same fold 0x0050B5F1
	// and W3DTerrainLogic overrides through the height map (0x00062DB3, 0x00062DD2,
	// 0x00062DF1, 0x00062E10); WorldBuilder does not name them, so they keep the
	// overrides' map spellings.
	virtual UnsignedByte rva00062DB3(Real x, Real y) const { return 0; }	// slot 21
	virtual UnsignedByte rva00062DD2(Real x, Real y) const { return 0; }	// slot 22
	virtual Bool rva00062DF1(Real x, Real y) const { return false; }	// slot 23
	virtual UnsignedByte rva00062E10(Real x, Real y) const { return 0; }	// slot 24
	virtual Real getWaterDepth(Real x, Real y);					// slot 25, 0x0027D815: isUnderwater's water height less the terrain height, else 0
	// Slots 26..32: Zero Hour's water-handle group. BFME 2 has two copies of the
	// first two (26/27 share 0x00062ACA, 28/29 share 0x00062AEC); the second names
	// are not known.
	virtual const WaterHandle *getWaterHandle(Real x, Real y, Real z);		// slot 26, 0x00062ACA (calls 0x0028170E)
	virtual const WaterHandle *getWaterHandleOther(Real x, Real y, Real z);	// slot 27, folded with 26
	virtual const WaterHandle *getWaterHandleByName(const AsciiString &name);	// slot 28, 0x00062AEC (jumps to 0x00282021)
	virtual const WaterHandle *getWaterHandleByNameOther(const AsciiString &name);	// slot 29, folded with 28
	virtual Real getWaterHeight(const WaterHandle *water);			// slot 30, 0x0027D85B (WorldBuilder name)
	virtual void setWaterHeight(const WaterHandle *water, Real height, Real damageAmount, Bool forcePathfindUpdate);	// slot 31, 0x00282E20
	virtual void changeWaterHeightOverTime(const WaterHandle *water, Real finalHeight, Real transitionTimeInSeconds, Real damageAmount);	// slot 32, 0x0027D88E (WorldBuilder name)
	virtual Waypoint *getFirstWaypoint();						// slot 33, 0x00062AC4 (returns the waypoint list head, the global after TheTerrainLogic)
	virtual Waypoint *getWaypointByName(const AsciiString &name);	// slot 34, 0x00281D4C
	virtual Waypoint *getWaypointByID(UnsignedInt id);			// slot 35, 0x0028333F
	virtual Waypoint *getClosestWaypointOnPath(const Coord3D *pos, const AsciiString &label);	// slot 36, 0x002812BF
	virtual Waypoint *getWaypointByPath(const AsciiString &label);	// slot 37, 0x002813EA (WorldBuilder: getFirstWaypointOnPath)
	virtual Bool isPurposeOfPath(Waypoint *way, const AsciiString &label);	// slot 38, 0x00281D92
	virtual PolygonTrigger *getTriggerAreaByName(const AsciiString &name);	// slot 39, 0x00281E47
	virtual Bridge *getFirstBridge() const { return m_bridgeListHead; }	// slot 40, the shared `mov eax,[ecx+0x40]; ret` 0x005C4AF5
	virtual Bridge *findBridgeAt(const Coord3D *loc) const;		// slot 41, 0x0027F30A
	virtual Bridge *findBridgeLayerAt(const Coord3D *loc, PathfindLayerEnum layer, Bool clip = false) const;	// slot 42, 0x0027F337
	virtual Bool objectInteractsWithBridgeLayer(Object *obj, Int layer, Bool considerBridgeHealth = true) const;	// slot 43, 0x002804B2
	virtual Bool objectInteractsWithBridgeEnd(Object *obj, Int layer) const;	// slot 44, 0x002805C1
	virtual Bool pickBridge(const Vector3 &from, const Vector3 &to, Vector3 *pos);	// slot 45, 0x00281ECA
	virtual void addBridgeToLogic(BridgeInfo *info, Dict *props, const AsciiString &bridgeTemplateName);	// slot 46, 0x00280294
	virtual void addLandmarkBridgeToLogic(Object *bridgeObj);		// slot 47, 0x0028125C
	virtual void deleteBridge(Bridge *bridge);					// slot 48, 0x00281F7F
	virtual void updateBridgeDamageStates();					// slot 49, 0x00281EA5
	virtual Bool rva00063082(const Coord3D *pos) const = 0;		// slot 50, __purecall (W3DTerrainLogic 0x00063082, which asks slot 11)

	// SubsystemInterface (table 0x00BFB28C)
	virtual void init();										// slot 1, the shared empty body (out of line: W3DTerrainLogic::init calls it)
	virtual void reset();										// slot 9, 0x00283567
	virtual void update();										// slot 10, 0x0027CD63

	// AreaSetObserver (tables 0x00BC5848 / 0x00BC5838); WorldBuilder names both.
	virtual void onAreaAddedToSet(Int id, StandingWaterArea *area);		// 0x00283C0F
	virtual void onRemovingAreaFromSet(Int id, StandingWaterArea *area);	// 0x002833A3
	virtual void onAreaAddedToSet(Int id, RiverArea *area);				// 0x00283C40
	virtual void onRemovingAreaFromSet(Int id, RiverArea *area);			// 0x002833C5

protected:
	virtual void loadPostProcess();								// Snapshot slot 1, 0x002820A0
	virtual const char *GetSnapshotName() const;				// Snapshot slot 2, 0x0028417C
	virtual void xfer(Xfer *xfer);								// Snapshot slot 3, 0x00283845

	static Bool parseWaypointDataChunk(DataChunkInput &file, DataChunkInfo *info, void *userData);	// 0x002811CA (Zero Hour's name; tail of the registered chunk parser)
	void buildBeacons();	// 0x00283E9C (newMap calls it)
	Bool parseWaypointData(DataChunkInput &file, DataChunkInfo *info, void *userData);	// 0x0027FFF3 (Zero Hour's name; the links chunk: count, then pairs of waypoint IDs)
	void addWaypointLink(Int id1, Int id2);	// 0x0027F009
	void addWaypoint(MapObject *mapObject);	// 0x002825AE
	AreaSet<StandingWaveArea> *getStandingWaveAreas() { return m_standingWaveAreas; }
	AreaSet<RiverArea> *getRiverAreas() { return m_riverAreas; }
	AreaSet<WaterWaveArea> *getWaterWaveAreas() { return m_waterWaveAreas; }

public:
	int rva0027F108(void *, float, int, int);
	Coord3D *rva0027F13C(Object *truck, const Coord3D *from, Real radius);	// 0x0027F13C (ResourceGatheringManager::rva004F5A67: the tree position found near the truck)
	Int rva0027F171(PolygonTrigger *trigger);
	void rva0027F1DD(const Coord3D *pos, Real radius);
	Object *rva00283D70(const Coord3D *position);	// 0x00283D70 (FireSpreadUpdate::update 0x0048B7FD: the object a forest-fire position belongs to)
	void rva0027F28E(const Coord3D *pos, float radius, int arg);	// 0x0027F28E (ElvenWoodSpecialPower::rva004C3B17, TaintSpecialPower::rva004C49AE)
	void rva0027F2B2(const Coord3D *pos, Real radius, Bool flag);
	void rva0027D1A4(const Coord3D *pos, float radius, int arg);	// 0x0027D1A4
	void freeAmbientLightmap();
	void LoadAmbientLightmap(const AsciiString &filename);

	struct ClosestTreeFinder
	{
		ClosestTreeFinder()
		{
			m_id = 0;
			m_tree = NULL;
			m_distSq = 10000000.0f;
			m_pos.zero();
		}
		void operator()(Rva0027D098 *tree, const Coord3D *pos);

		Coord3D m_pos;
		UnsignedInt m_id;
		Real m_distSq;
		Rva0027D098 *m_tree;
	};

	struct ClosestReachableTreeFinder
	{
		ClosestReachableTreeFinder(Object *obj)
		{
			m_id = 0;
			m_tree = NULL;
			m_distSq = 10000000.0f;
			m_obj = obj;
			m_pos.zero();
		}
		void operator()(Rva0027D098 *tree, const Coord3D *pos);

		Coord3D m_pos;
		UnsignedInt m_id;
		Real m_distSq;
		Rva0027D098 *m_tree;
		Object *m_obj;
	};

	struct CountTreesInTriggerFunctor
	{
		void operator()(Rva0027D098 *tree, const Coord3D *pos);

		Int m_count;
		PolygonTrigger *m_trigger;
	};

	struct SetTreeVisualIntFunctor
	{
		void operator()(Rva0027D098 *tree, const Coord3D *pos);

		Int m_arg;
	};

	struct SetTreeVisualBoolFunctor
	{
		SetTreeVisualBoolFunctor(Bool flag) : m_flag(flag) {}
		void operator()(Rva0027D098 *tree, const Coord3D *pos);

		Bool m_flag;
	};

	struct TgaHeader
	{
		UnsignedByte idLength;
		UnsignedByte colorMapType;
		UnsignedByte imageType;
		UnsignedByte colorMapSpec[5];
		UnsignedShort xOrigin;
		UnsignedShort yOrigin;
		UnsignedShort width;
		UnsignedShort height;
		UnsignedByte bitsPerPixel;
		UnsignedByte imageDescriptor;
	};

	template <class Functor>
	void iterateTreesNearPoint(const Coord3D *pos, Real radius, Functor *functor, UnsignedByte skipFlagged, Int filterMode);
	void rva00283CE7(UnsignedInt id);				// removes the tree with this id
	Bool rva002814EF(const Vector3 *from, const Vector3 *to, Vector3 *hit);	// (W3DView::screenToTerrain: where the ray meets the water)
	void addTree(const ThingTemplate *tmpl, const Coord3D *pos, const Matrix3D *mtx, Real scale);	// 0x00283642
	void rva00280176(const ThingTemplate *tmpl, const Coord3D *pos, const Matrix3D *mtx, Real scale);	// 0x00280176
	void rva0027D3D9(const ThingTemplate *tmpl, const Coord3D *pos, const Matrix3D *mtx, Real scale);	// 0x0027D3D9
	void getBridgeAttackPoints(const Object *bridge, TBridgeAttackInfo *info);
	PathfindLayerEnum getHighestLayerForDestination(const Coord3D *, bool = false);
	PathfindLayerEnum getLayerForDestination(Object *obj, const Coord3D *pos);
protected:
	void deleteWaypoints();
	void deleteBridges();							// 0x0027D5AD (frees the bridge list; Zero Hour's name)
public:
	Int getPartitionBucket(Real *pos);	// 0x0027D0D6 (the 50 by 50 grid cell holding a position's x and y)
	Bool isBridgeRepaired(const Object *bridge);	// 0x0027D40B
	Bool isBridgeBroken(const Object *bridge);	// 0x0027D447
	void setActiveBoundary(Int boundary);	// 0x0028069E (ScriptActions::doBorderSwitch 0x003BC3A8)
	void rva0028449F(const Coord3D *pos, const GeometryInfo &geometry, Real angle);
	void flattenTerrain(Object *obj);
	// ScriptConditions::evaluateBridgeBroken/Repaired (0x003E3D95, 0x003E3DC6)
	// test the byte at +0x44 before asking about a bridge.
	Bool anyBridgesDamageStatesChanged() const { return m_bridgeDamageStatesChanged; }

	Int m_unk0x18[3];							// +0x18 (W3DTerrainLogic's ctor clears +0x18 again)
	unsigned char *m_unk0x24;					// +0x24 the ambient lightmap's RGB pixels, 3 bytes each (blue first)
	UnsignedInt m_unk0x28;						// +0x28 its width
	UnsignedInt m_unk0x2C;						// +0x2C its height
	unsigned char m_unk0x30[0xC];				// +0x30 a vector
	Int m_unk0x3C;								// +0x3C
	Bridge *m_bridgeListHead;					// +0x40 (Zero Hour name; getFirstBridge, slot 40)
	Bool m_bridgeDamageStatesChanged;			// +0x44
	Int m_unk0x48;								// +0x48 (1 in the ctor)
	AsciiString m_filenameString;				// +0x4C the map file name loadMap stores
	AreaSet<WaterArea> *m_waterAreas;			// +0x50 the observer overrides insert into it
	AreaSet<StandingWaveArea> *m_standingWaveAreas;	// +0x54 handed to the terrain visual by loadMap
	AreaSet<RiverArea> *m_riverAreas;			// +0x58 handed to the terrain visual by loadMap
	AreaSet<WaterWaveArea> *m_waterWaveAreas;		// +0x5C the fourth set (same ctor)
	Bool m_unk0x60;								// +0x60
	unsigned char m_unk0x64[0x4];				// +0x64 a _List_base
	// Zero Hour's dynamic water list: update walks it backwards, raising or lowering each table toward its
	// target height and dropping an entry once it arrives.
	enum { MAX_DYNAMIC_WATER = 64 };
	struct DynamicWaterEntry
	{
		const WaterHandle *waterTable;	///< the water table to dynamically adjust
		Real changePerFrame;			///< how much to change the water height each frame
		Real targetHeight;				///< the target height
		Real damageAmount;				///< max damage that objects take when the water reaches them
		Real currentHeight;				///< the height kept here, since some tables store integer heights
	} m_waterToUpdate[MAX_DYNAMIC_WATER];		// +0x68
	Int m_numWaterToUpdate;						// +0x568
	std::map<UnsignedInt, Waypoint *> m_waypointMap;	// getWaypointByID's cache (Waypoint's constructor and destructor clear it)
	std::vector<Rva0027D098 *> m_unk0x578;		// +0x578 the tree records
	Rva00283CB3 *m_unk0x584;					// +0x584, built from a Real and an Int
	Short m_treePartition[50 * 50];				// 50x50 grid of tree list heads (-1 when empty)
	Int m_unk0x1910;							// +0x1910
	Bool m_unk0x1914;							// +0x1914
	Real m_unk0x1918;							// +0x1918
};
// SIZE 0x191C
typedef char TerrainLogicSize[(sizeof(TerrainLogic) == 0x191C) ? 1 : -1];
typedef char TerrainLogicWaypointMapOffset[(offsetof(TerrainLogic, m_waypointMap) == 0x56C) ? 1 : -1];
typedef char TerrainLogicWaterOffset[(offsetof(TerrainLogic, m_waterAreas) == 0x50) ? 1 : -1];
typedef char ClosestTreeFinderSize[(sizeof(TerrainLogic::ClosestTreeFinder) == 0x18) ? 1 : -1];
typedef char ClosestReachableTreeFinderSize[(sizeof(TerrainLogic::ClosestReachableTreeFinder) == 0x1C) ? 1 : -1];
typedef char CountTreesInTriggerFunctorSize[(sizeof(TerrainLogic::CountTreesInTriggerFunctor) == 0x08) ? 1 : -1];
typedef char SetTreeVisualIntFunctorSize[(sizeof(TerrainLogic::SetTreeVisualIntFunctor) == 0x04) ? 1 : -1];
typedef char SetTreeVisualBoolFunctorSize[(sizeof(TerrainLogic::SetTreeVisualBoolFunctor) == 0x01) ? 1 : -1];
typedef char TgaHeaderSize[(sizeof(TerrainLogic::TgaHeader) == 18) ? 1 : -1];

// The tree-removal cursor the footprint walks use; the destructor-style helper frees the pointed-to tree record.
class BfmeX1035;
class BfmeT1035
{
public:
	void bfmeUse1035(BfmeX1035 *tree, Int flag);	// 0x002842CD

	Int m_value;
};

void __stdcall bfmeGo1035C(BfmeX1035 *tree, Int flag);	// 0x0028447F

extern TerrainLogic *TheTerrainLogic;

#endif
