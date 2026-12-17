// Native callback registration owners used by AptCallbackHost.
#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "Common/Vector.h"

class AptCommandMap;
class AptCustomRender;
class AptExternHandler;
class AptOverButtonHandler;
class Image;

class AptCommandMapAdder
{
public:
	~AptCommandMapAdder();
	void AddCommandMap(const AsciiString &name, AptRef<AptCommandMap> callback);
	void RemoveAll();

private:
	_STL::vector<AsciiString> m_names;
};

class AptExternHandlerAdder
{
public:
	~AptExternHandlerAdder();
	void AddExternHandler(const AsciiString &name, int movieLevel, AptRef<AptExternHandler> callback);
	void RemoveAll();

private:
	_STL::vector<AsciiString> m_names;
};

class AptOverButtonHandlerAdder
{
public:
	~AptOverButtonHandlerAdder();
	void AddOverButtonHandler(const AsciiString &name, AptRef<AptOverButtonHandler> callback);

private:
	struct LevelHandler
	{
		int m_movieLevel;
		AsciiString m_name;
	};

	_STL::vector<AsciiString> m_names;
	_STL::vector<LevelHandler> m_levelHandlers;
};

class AptCustomRenderAdder
{
public:
	~AptCustomRenderAdder();
	void AddCustomRender(const AsciiString &name, AptRef<AptCustomRender> callback);
	void RemoveAll();

private:
	_STL::vector<AsciiString> m_names;
};

// Entry compared by movie level, then by name.
struct Rva00523DB7
{
	int m_movieLevel;
	AsciiString m_name;
};

bool Rva00523EFFEqual(const Rva00523DB7 *left, const Rva00523DB7 *right);

// Name registry cleared through AptPlayer; the class identity is unconfirmed.
class Rva0052416D
{
public:
	void rva00524222(const AsciiString &name);

private:
	_STL::vector<AsciiString> m_names;
};

// Over-button registry teardown; the class identity is unconfirmed.
class Rva00524021
{
public:
	void rva00523F8C();

private:
	_STL::vector<AsciiString> m_names;
	_STL::vector<_STL::pair<int, AsciiString> > m_levelHandlers;
};

class AptTimer;

class AptTimerAdder
{
public:
	~AptTimerAdder();
	void AddTimer(const AsciiString &name, AptRef<AptTimer> timer);
	void RemoveAll();

private:
	_STL::vector<AsciiString> m_names;
};

class AptCallbackAdders
{
public:
	~AptCallbackAdders();
	void RemoveAll();
	void rva00524306(const StringBase<char> &name);
	void rva00524725(const AsciiString &name, const Image *image);
	void rva00524767(const AsciiString &name, const AsciiString &asset);

private:
	_STL::vector<AsciiString> m_names;
};
