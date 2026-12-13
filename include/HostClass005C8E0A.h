#pragma once

#include "TargetObj005C8DBF.h"

struct HostClass005C8E0AEntry
{
	TargetObj005C8DBF *target;
	int unused4;
	float value;
};

class HostClass005C8E0A
{
public:
	void method_005C8E0A();
	void method_005C9069();

private:
	char m_pad[0x38];
	HostClass005C8E0AEntry *m_begin;
	HostClass005C8E0AEntry *m_end;
};
