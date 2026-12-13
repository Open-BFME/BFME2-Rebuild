// platformsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005B6E32 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005B6E32 size=159 name=?Probe@Rva005B6E32Box@@SAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005B6ED1 size=45 name=??0BfmeThingTTD@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005B6EFE size=32 name=??1BfmeThingTTD@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005B6F1E size=242 name=?rva005B6F1E@Rva005B6F1E@@QAEXPBG0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005B7010 size=34 name=?rva005B7010@Rva005B7010@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005B7032 size=213 name=?applicationIsEnabled@BfmeThingTTD@@QAE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005B7107 size=307 name=?init@Rva00690CB0Owner@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005B723A size=101 name=?Run@Rva005B723ABox@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include <new>
#include "Common/BfmeThingTTD.h"

BfmeThingTTD::BfmeThingTTD()
	: m_first(0), m_second(0), m_flagA(false), m_flagB(false), m_flagC(false), m_comResult(E_FAIL), m_interface(0)
{
	m_comResult = CoInitializeEx(0, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
}

BfmeThingTTD::~BfmeThingTTD()
{
	if (m_first)
		::operator delete[](m_first);
	if (m_second)
		::operator delete[](m_second);
}

bool BfmeThingTTD::applicationIsEnabled()
{
	INetFwAuthorizedApplication *application = 0;
	INetFwAuthorizedApplications *applications = 0;
	VARIANT_BOOL enabled;

	m_flagB = false;
	if (FAILED(m_interface->get_AuthorizedApplications(&applications)))
	{
		if (applications)
			applications->Release();
		return false;
	}

	BSTR path = SysAllocString(m_second);
	if (!SysStringLen(path))
	{
		if (applications)
			applications->Release();
		return false;
	}

	if (SUCCEEDED(applications->Item(path, &application)))
	{
		if (FAILED(application->get_Enabled(&enabled)) || !enabled)
		{
			if (application)
				application->Release();
			if (applications)
				applications->Release();
			SysFreeString(path);
			return false;
		}
		m_flagB = true;
	}

	SysFreeString(path);
	if (application)
		application->Release();
	if (applications)
		applications->Release();
	return m_flagB;
}
