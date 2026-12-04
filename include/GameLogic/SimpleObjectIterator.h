// SimpleObjectIterator.h: the list of objects a range query returns, optionally sorted.
//
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
//
// BFME 2 keeps the records in an STLport deque where Zero Hour links pool-allocated clumps. The base class carries the
// interface Zero Hour calls ObjectIterator; that name belongs to a different value type in GameLogic/ObjectIterator.h.
#pragma once
#ifndef BFME2_SIMPLEOBJECTITERATOR_H
#define BFME2_SIMPLEOBJECTITERATOR_H

#include <algorithm>
#include <deque>

#include "Common/GameType.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/Object.h"

enum IterOrderType
{
	ITER_FASTEST,
	ITER_SORTED_NEAR_TO_FAR,
	ITER_SORTED_FAR_TO_NEAR,
	ITER_SORTED_CHEAP_TO_EXPENSIVE,
	ITER_SORTED_EXPENSIVE_TO_CHEAP
};

struct SimpleObjectIteratorClump
{
	SimpleObjectIteratorClump(Object *obj, Real numeric) : m_obj(obj), m_numeric(numeric) {}
	// retail copies the record member by member wherever a sort helper passes it by value
	SimpleObjectIteratorClump(const SimpleObjectIteratorClump &that) : m_obj(that.m_obj), m_numeric(that.m_numeric) {}

	Object *m_obj;
	Real m_numeric;
};

struct ClumpSortNearToFar
{
	bool operator()(const SimpleObjectIteratorClump &a, const SimpleObjectIteratorClump &b) const
	{
		return a.m_numeric < b.m_numeric;
	}
};

struct ClumpSortFarToNear
{
	bool operator()(const SimpleObjectIteratorClump &a, const SimpleObjectIteratorClump &b) const
	{
		return b.m_numeric < a.m_numeric;
	}
};

struct ClumpSortCheapToExpensive
{
	bool operator()(const SimpleObjectIteratorClump &a, const SimpleObjectIteratorClump &b) const
	{
		return a.m_obj->getTemplate()->m_buildCost < b.m_obj->getTemplate()->m_buildCost;
	}
};

struct ClumpSortExpensiveToCheap
{
	bool operator()(const SimpleObjectIteratorClump &a, const SimpleObjectIteratorClump &b) const
	{
		return b.m_obj->getTemplate()->m_buildCost < a.m_obj->getTemplate()->m_buildCost;
	}
};

class ObjectIteratorInterface
{
public:
	virtual ~ObjectIteratorInterface() {}
	virtual Object *first() = 0;
	virtual Object *next() = 0;
};

class SimpleObjectIterator : public ObjectIteratorInterface
{
public:
	typedef _STL::deque<SimpleObjectIteratorClump> ClumpList;

	SimpleObjectIterator();
	virtual ~SimpleObjectIterator();
	virtual Object *first();
	virtual Object *next();

	Object *nextWithNumeric(Real *numeric);
	void insert(Object *obj, Real numeric);
	void sort(IterOrderType order);

private:
	ClumpList::iterator m_curClump;
	ClumpList m_clumps;
};

#endif // BFME2_SIMPLEOBJECTITERATOR_H
