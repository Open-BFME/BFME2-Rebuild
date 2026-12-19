// AerialPathfind.h: the aerial pathfinder subsystem (TheAerialPathfinder).
//
// Target facts:
// - Single inheritance from SubsystemInterface. The constructor runs
//   SubsystemInterface's constructor, installs this class's virtual table,
//   zero-initializes the unresolved flags word via a folded one-word bit-set
//   constructor, constructs the no-fly-zone list, and sets bits 3 and 5 in
//   the flags word.
// - Virtual table holds the fourteen SubsystemInterface slots:
//   - Overrides on AerialPathfinder: destructor (slot 0, own scalar deleting
//     destructor), init (slot 1, bare return), reset (slot 9, adjusts this to
//     the no-fly-zone list and clears it), update (slot 10, bare return).
//   - Inherited unchanged from SubsystemInterface:
//     - slot 2  loadIniFilesFromLegend: SubsystemInterface out-of-line body
//     - slot 3  postProcessLoad: empty body (bare return)
//     - slot 4  attemptReload: returns false
//     - slot 5  attemptRefresh: returns false
//     - slot 6  getFieldParse: returns NULL
//     - slot 7  postReload: empty body (returns, pops 1 arg)
//     - slot 8  clearReloadState: empty body (bare return)
//     - slot 11 dumpToCSV: returns false
//     - slot 12 draw: empty body (bare return)
//     - slot 13 updatePhase: empty body (returns, pops 1 arg)
// - addNoFlyZone appends a (PolygonTrigger *, Real) pair to the list, and
//   getNoFlyZoneHeight walks the list reading each pair's area and height.
#pragma once
#ifndef BFME2_AERIALPATHFIND_H
#define BFME2_AERIALPATHFIND_H

#include <stddef.h>
#include <utility>
#include "Common/GameType.h"
#include "Common/StlList.h"
#include "Common/SubsystemInterface.h"

class PolygonTrigger;
class Rva00375A73Context;
struct Rva00375A73Coord;

class AerialPathfinder : public SubsystemInterface
{
public:
	AerialPathfinder();
	virtual ~AerialPathfinder();	// slot 0: scalar deleting destructor for this class

	virtual void init() {}		// slot 1: empty body (bare return)
	virtual void reset();		// slot 9: adjusts this to m_noFlyZones and clears the list
	virtual void update() {}	// slot 10: empty body (bare return)

	void addNoFlyZone(PolygonTrigger *area, float height);
	Real getNoFlyZoneHeight(Real, Real);
	bool rva00375A73(Rva00375A73Context *context, float distance, Rva00375A73Coord *result);

private:
	// Unresolved one-word bit-set field: zeroed by a folded one-word BitFlags
	// constructor and OR'd with bits 3 and 5 in AerialPathfinder's constructor;
	// exact BitFlags specialization remains unconfirmed pending a consumer.
	UnsignedInt m_unk0x0C;
	_STL::list<_STL::pair<PolygonTrigger *, Real> > m_noFlyZones;
};
typedef char AerialPathfinderSize[(sizeof(AerialPathfinder) == 0x14) ? 1 : -1];

extern AerialPathfinder *TheAerialPathfinder;

#endif
