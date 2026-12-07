#pragma once

#include "Apt/AptRef.h"

class InGameSimpleHelp;

// The in-game help box, as the panels that fill it see it. Each public member
// forwards to one of the four slots below through a shared vcall thunk; the
// interface's own table is four pure-call slots, which the movie clip's
// destructor restores.
class InGameHelpBox
{
public:
	void showHelp(AptRef<InGameSimpleHelp> &help);
	InGameSimpleHelp *getHelp();
	void hideHelp();

protected:
	~InGameHelpBox() {}

	virtual void DoShow(const AptRef<InGameSimpleHelp> &help) = 0;
	virtual void DoRequestHide() = 0;
	virtual bool DoIsShown() const = 0;
	virtual InGameSimpleHelp *DoGetContent() const = 0;
};
