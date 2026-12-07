// InGamePlanningModeInterface.h: the Apt movie shown while the local player is
// in planning mode. The target ledger names the implementation object two ways:
// one for its Apt callbacks and one for its update, and two more for the owners
// that hold a pointer to it. Only the members those bodies use are declared.
#pragma once
#ifndef BFME2_INGAMEPLANNINGMODEINTERFACE_H
#define BFME2_INGAMEPLANNINGMODEINTERFACE_H

#include "Common/AsciiString.h"

class InGamePlanningModeInterface
{
public:
	class Impl
	{
	public:
		void Update();
	};
};

// The implementation object as its constructor and Apt command callbacks see it.
class Rva00527FA7
{
public:
	enum MovieState
	{
		MOVIE_CLOSED = 0,
		MOVIE_OPEN = 2
	};

	void OnOpened(const char *args);
	void OnClosed(const char *args);
	void OnCancel(const char *args);
	void OnDeleteAction(const char *args);
	void OnExecute(const char *args);

private:
	int m_movieLevel;			// +0x00
	AsciiString m_movieName;	// +0x04
	int m_state;				// +0x08
};

// Holds the implementation and forwards the update to it.
class Rva00527F65PlanningUpdateForward
{
public:
	void update();

private:
	InGamePlanningModeInterface::Impl *m_impl;
};

// The implementation object as its owning pointer destroys it.
class Rva00527E53
{
public:
	~Rva00527E53();
};

class Rva00527F88
{
public:
	void clear();

private:
	Rva00527E53 *m_impl;
};

#endif
