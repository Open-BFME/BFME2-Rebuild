#pragma once

#include "Apt/AptRef.h"

// A message box retains its callback until the corresponding button is used.
class MessageBoxCallback : public AptRefTarget
{
public:
	virtual void invoke() = 0;
};

// The ledger retains this spelling for the null-checked callback handle.
class BfmeA1042N : public AptRef<MessageBoxCallback>
{
public:
	void bfmeGo1042D();
};
