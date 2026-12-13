// The movie frame owns its separate 0x1C-byte implementation. Retail
// 0x57C499 installs table VA 0x86F304 and stores the implementation at +4.
#pragma once

#include <stddef.h>
#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

class AptContentLoadedCallback : public AptRefTarget
{
public:
	virtual void invoke(int movieLevel, const AsciiString &contentName) = 0;
};

// The ledger spells the callback handle by its folded row name.
struct TreeHintRef00217D4C : public AptRef<AptContentLoadedCallback>
{
	TreeHintRef00217D4C() {}
	TreeHintRef00217D4C(AptContentLoadedCallback *target) : AptRef<AptContentLoadedCallback>(target) {}
	void invoke(int movieLevel, const AsciiString &contentName);
};

class AptLoadMovieFrame
{
public:
	AptLoadMovieFrame(int movieLevel, AsciiString frameName);
	virtual ~AptLoadMovieFrame();

	class Impl
	{
	public:
		void UnloadContent();
		void OnContentLoaded(const char *contentPath);
		void LoadContent(const AsciiString &contentPath, const TreeHintRef00217D4C &callback);

		int m_movieLevel;
		AsciiString m_frameName;
		AptCommandMapAdder m_commands;
		TreeHintRef00217D4C m_onContentLoaded;
		bool m_contentLoaded;
	};

private:
	Impl *m_impl;
};

// Owners the ledger still spells by placeholder: the implementation as its
// destructor row names it, both forwarding members and the owning pointer.
class Rva0057C2D4Elem
{
public:
	~Rva0057C2D4Elem();
};

class Rva0057C2CC
{
public:
	virtual ~Rva0057C2CC();
	void rva0057C2CC();

	AptLoadMovieFrame::Impl *m_impl;
};

class Rva0057C394
{
public:
	virtual ~Rva0057C394();
	void rva0057C394(const AsciiString &contentPath, const TreeHintRef00217D4C &callback);

	AptLoadMovieFrame::Impl *m_impl;
};

class Rva0057C39C
{
public:
	void clear();

	Rva0057C2D4Elem *m_impl;
};

typedef char AptLoadMovieFrameSizeCheck[sizeof(AptLoadMovieFrame) == 0x08 ? 1 : -1];
typedef char AptLoadMovieFrameImplSizeCheck[sizeof(AptLoadMovieFrame::Impl) == 0x1C ? 1 : -1];
typedef char AptLoadMovieFrameCallbackOffset[offsetof(AptLoadMovieFrame::Impl, m_onContentLoaded) == 0x14 ? 1 : -1];
