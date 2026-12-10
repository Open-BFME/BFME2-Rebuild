// The Apt movie scroll bar: a public handle over a private implementation that mirrors
// its state into the movie clip and reports position changes to the registered listeners.
#pragma once
#ifndef BFME2_APTSCROLLBAR_H
#define BFME2_APTSCROLLBAR_H

#include "Common/AsciiString.h"
#include "Common/Vector.h"
#include "GameClient/AptCallbackAdders.h"

class AptScrollBar;

// The scroll bar's destructor reports itself through the first slot and a
// position change through the second; the base bodies do nothing.
class AptScrollBarListener
{
public:
	virtual void OnScrollBarDestroyed(AptScrollBar *scrollBar);
	virtual void OnScrollBarPosChanged(int source, float position);
};

// One deferred listener call that carries an integer and a float.
class Rva005D48DB
{
public:
	typedef void (AptScrollBarListener::*Method)(int, float);

	void rva005D48DB(void *listener);

	Method m_method;
	int m_source;
	float m_position;
};

class AptScrollBar
{
public:
	class Impl;

	virtual ~AptScrollBar();
	virtual void setPosition(float position);

	_STL::vector<AptScrollBarListener *> m_listeners;
	unsigned int m_listenerCursor;
	Impl *m_impl;
};

class AptScrollBar::Impl
{
public:
	void SetEnabled(bool enabled);
	void SetVisible(bool visible);
	void SetPageSize(float pageSize);
	void SetLineSize(float lineSize);
	void SetPos(float position);

	AptScrollBar *m_owner;
	int m_movieLevel;
	AsciiString m_name;
	AptCommandMapAdder m_commandMaps;
	float m_pageSize;
	float m_lineSize;
	float m_position;
	bool m_enabled;
	bool m_visible;
};

class Rva005D4867 : public AptScrollBar::Impl
{
public:
	void rva005D4867(const char *position);
};

class Rva005D48F0ByteChaseField : public AptScrollBar
{
public:
	unsigned char get() const;
};

class Rva005D48F7ByteChaseField : public AptScrollBar
{
public:
	unsigned char get() const;
};

class Rva005D48FEFloatChaseField : public AptScrollBar
{
public:
	float get() const;
};

class Rva005D4905FloatChaseField : public AptScrollBar
{
public:
	float get() const;
};

class Rva005D490CFloatChaseField : public AptScrollBar
{
public:
	float get() const;
};

class Rva005D49CD : public AptScrollBar
{
public:
	void rva005D49CD(bool enabled);
	void rva005D49D5(bool visible);
};

class Rva005D4BAE : public AptScrollBar
{
public:
	void rva005D4BAE(float pageSize);
};

class Rva005D4BC1 : public AptScrollBar
{
public:
	void rva005D4BC1(float lineSize);
};

class Rva005D4BD4 : public AptScrollBar
{
public:
	void rva005D4BD4(float position);
};

#endif
