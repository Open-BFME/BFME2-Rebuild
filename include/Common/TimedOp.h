// TimedOp.h: the queue of pending timed operations. Each queue node holds a
// reference-counted callback; only the head node is driven each frame and is
// dropped once its callback reports completion.
#pragma once
#ifndef BFME2_TIMEDOP_H
#define BFME2_TIMEDOP_H

#include <stddef.h>
#include <exception>
#include "Apt/AptRef.h"

// Thrown when a functor handle is invoked without a target.
class FunctorNotSet : public std::exception
{
public:
	FunctorNotSet();
	FunctorNotSet(const FunctorNotSet &other);
};

// The callback a timed operation drives: it is advanced by the seconds elapsed
// since the operation started, `first` set on the first call. The result's
// bit 1 marks the operation finished.
class TimedOperation : public AptRefTarget
{
public:
	virtual unsigned int update(float elapsed, bool first) = 0;	// slot 1
};

// The node's handle to its callback; invoking an empty one throws FunctorNotSet.
class TimedOperationRef : public AptRef<TimedOperation>
{
public:
	TimedOperationRef(const AptRef<TimedOperation> &op) : AptRef<TimedOperation>(op) {}
	unsigned int update(float elapsed, bool first);
};

// One node of the queue.
class TimedOp
{
public:
	TimedOp(AptRef<TimedOperation> op, int id)
		: m_next(NULL), m_op(op), m_started(false), m_startTime(0), m_id(id) {}
	virtual ~TimedOp() {}								// slot 0

	void append(TimedOp *op);
	void remove(TimedOp *op);
	unsigned int update();

	TimedOp *m_next;									// +0x04
	TimedOperationRef m_op;								// +0x08
	bool m_started;										// +0x0C
	unsigned int m_startTime;							// +0x10 timeGetTime at the first update
	int m_id;											// +0x14
};
// SIZE 0x18

extern TimedOp *TheTimedOps;
extern int TheNextTimedOpId;

#endif
