// PhaseListenerList.h: the listener list a manual phase end walks, and the
// visitors that walk it. Names are invented from use.
#pragma once
#ifndef BFME2_PHASELISTENERLIST_H
#define BFME2_PHASELISTENERLIST_H

class PhaseListener;

// A visit returns false to end the walk.
struct Visitor005CCCD0
{
	virtual bool Visit(PhaseListener *listener) = 0;
	~Visitor005CCCD0() {}
};

template <class Listener>
class ListenerPresenceVisitor : public Visitor005CCCD0
{
public:
	virtual bool Visit(Listener *listener);

	bool m_found;									// +0x04
};

// One instantiation for each pass over the list.
template <int Pass>
class ListenerPassVisitor : public Visitor005CCCD0
{
public:
	virtual bool Visit(PhaseListener *listener);
};

// Two views of the same list object, under the names the ledger gives its methods.
class Rva005CCD36
{
public:
	void rva005CCD36(Visitor005CCCD0 *visitor);
};

class Rva005CCBB0
{
public:
	void rva005CCBB0();
	void rva005CCBC0();
};

#endif
