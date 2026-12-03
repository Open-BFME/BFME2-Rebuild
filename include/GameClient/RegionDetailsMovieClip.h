// Strategic HUD region details panel: a tabbed panel of up to three pages, and its Apt-side Impl.
#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
struct PageNameEntry
{
	int page;
	const char *name;
};
extern const PageNameEntry s_pageNames[3];

// The panel owns its Impl. Its first slot after the destructor builds the
// page for a tab when the page's clip loads; the second is told when the
// current page changes and is empty in the base.
class RegionDetailsMovieClip
{
public:
	class Impl;
	class Page;

	RegionDetailsMovieClip(int level, const AsciiString &name, int firstPage);
	virtual ~RegionDetailsMovieClip();
	virtual AptRef<Page> CreatePage(int page, int level, const AsciiString &name) = 0;
	virtual void OnCurrentPageChanged(int page);

private:
	Impl *m_impl;	// +0x04, owned
};

// One page of the panel, shown and hidden as its tab is selected.
class RegionDetailsMovieClip::Page : public AptRefTarget
{
public:
	virtual void Show();
	virtual void Hide();
};

class RegionDetailsMovieClip::Impl
{
public:
	enum
	{
		PAGE_COUNT = 3
	};

	Impl(RegionDetailsMovieClip *owner, int level, const AsciiString &name, int firstPage);
	~Impl();

	void OnTabClicked(const char *path);
	void SetPageEnabled(int page, bool enabled);
	void ShowPage(int page);
	void HidePage(int page);
	void OnPageLoaded(const char *params);
	void SetTabsState(int page);
	void SetCurrentPage(int page);
	void OnPageUnloaded(const char *params);

private:
	RegionDetailsMovieClip *m_owner;	// +0x00
	int m_level;						// +0x04
	AsciiString m_name;					// +0x08
	int m_firstPage;					// +0x0C, shown once its clip loads
	AptCommandMapAdder m_commands;		// +0x10
	AptRef<Page> m_pages[PAGE_COUNT];	// +0x1C
	int m_currentPage;					// +0x28, starts at -1
	int m_requestedPage;				// +0x2C, starts at -1
	bool m_pageEnabled[PAGE_COUNT];		// +0x30, all start enabled
};

typedef char RegionDetailsMovieClip_size[(sizeof(RegionDetailsMovieClip) == 8) ? 1 : -1];
typedef char RegionDetailsMovieClip_Impl_size[(sizeof(RegionDetailsMovieClip::Impl) == 0x34) ? 1 : -1];
}
