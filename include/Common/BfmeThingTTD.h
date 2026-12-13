#pragma once

#define _WIN32_DCOM
#include <windows.h>
#include <objbase.h>
#include <netfw.h>

class BfmeThingTTD
{
public:
	BfmeThingTTD();
	~BfmeThingTTD();

	bool applicationIsEnabled();

private:
	wchar_t *m_first;
	wchar_t *m_second;
	bool m_flagA;
	bool m_flagB;
	bool m_flagC;
	HRESULT m_comResult;
	INetFwProfile *m_interface;
};