#pragma once

#include "Apt/AptRef.h"

class InGameSimpleHelp;

// The in-game help box. Each of these members forwards to a virtual of the box.
class InGameHelpBox
{
public:
	void showHelp(AptRef<InGameSimpleHelp> &help);
	InGameSimpleHelp *getHelp();
	void hideHelp();
};
