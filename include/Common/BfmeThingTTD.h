#pragma once

#define _WIN32_DCOM
#include <windows.h>
#include <objbase.h>

class BfmeThingTTD
{
public:
	BfmeThingTTD();
	~BfmeThingTTD();

private:
	wchar_t *m_first;
	wchar_t *m_second;
	bool m_flagA;
	bool m_flagB;
	bool m_flagC;
	HRESULT m_comResult;
	IUnknown *m_interface;
};