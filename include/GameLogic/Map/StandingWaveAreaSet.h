// StandingWaveAreaSet.h: the standing-wave area set the map loader fills and the
// view that records each area under its id and tells its observers.
#pragma once
#ifndef BFME2_STANDINGWAVEAREASET_H
#define BFME2_STANDINGWAVEAREASET_H

#include "Apt/AptRef.h"

class StandingWaveArea : public AptRefTarget
{
};

typedef AptRef<StandingWaveArea> StandingWaveAreaRef;

class StandingWaveAreaSetModel;

class StandingWaveAreaObservable
{
public:
	virtual ~StandingWaveAreaObservable();
	void notifyRemoved();

private:
	char m_observableState[0x2C];
};

class StandingWaveAreaSetListener
{
public:
	virtual void onSetCreated(StandingWaveAreaSetModel *set);
	virtual void onSetChanged(StandingWaveAreaSetModel *set);
	virtual void onSetCleared(StandingWaveAreaSetModel *set);
	virtual void onSetRemoved(StandingWaveAreaSetModel *set);
};

class StandingWaveAreaSetListenerList
{
public:
	void forEach(void (StandingWaveAreaSetListener::*method)(StandingWaveAreaSetModel *), StandingWaveAreaSetModel *set);
};

class StandingWaveAreaPolygon
{
public:
	virtual ~StandingWaveAreaPolygon();
	virtual void slot1();
	virtual void slot2();
	virtual void slot3();
	virtual void slot4();
	virtual void slot5();
	virtual void slot6();
	virtual void slot7();
	virtual void slot8();
	virtual void slot9();
	virtual void slot10();
	virtual void slot11();
	virtual void onRemoved();

private:
	char m_polygonState[0x34];
};

class StandingWaveAreaSetModel : public StandingWaveAreaObservable, public StandingWaveAreaPolygon
{
public:
	virtual void onRemoved();

private:
	StandingWaveAreaSetListenerList m_removalListeners;
};

class StandingWaveAreaSetView;

struct StandingWaveAreaEntry
{
	StandingWaveAreaEntry(int id, StandingWaveAreaRef area);

	int m_id;
	StandingWaveAreaRef m_area;
};

class StandingWaveAreaEntryList
{
public:
	void push_back(const StandingWaveAreaEntry &entry);

private:
	char m_storage[0x10];
};

class StandingWaveAreaSetObserver
{
public:
	virtual void onSetDestroyed(StandingWaveAreaSetView *set);
	virtual void onAreaAdded(StandingWaveAreaSetView *set, StandingWaveArea *area);
};

class StandingWaveAreaSetObserverList
{
public:
	void forEach(void (StandingWaveAreaSetObserver::*method)(StandingWaveAreaSetView *, StandingWaveArea *),
		StandingWaveAreaSetView *set, StandingWaveArea *area);

private:
	char m_storage[0x10];
};

class StandingWaveAreaSetView
{
public:
	void insert(int id, StandingWaveAreaRef area);

private:
	StandingWaveAreaSetObserverList m_observers;
	int m_nextId;
	StandingWaveAreaEntryList m_entries;
};

#endif
