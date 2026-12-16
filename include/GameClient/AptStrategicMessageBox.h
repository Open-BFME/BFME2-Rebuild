// The strategic variant of the shared Apt message-box movie.
// Retail 0x54C770 constructs the common base before installing its table at RVA 0x86A6A4.
#pragma once

#include "GameClient/AptMessageBoxMovieClip.h"

class AptStrategicMessageBox : public AptMessageBoxMovieClip
{
public:
	AptStrategicMessageBox();
	virtual ~AptStrategicMessageBox();

	static void CreateSingleton();
	static void rva0054C729();	// deletes the box, if there is one
};

extern AptStrategicMessageBox *TheAptStrategicMessageBox;

typedef char AptStrategicMessageBoxSizeCheck[sizeof(AptStrategicMessageBox) == 0x08 ? 1 : -1];
