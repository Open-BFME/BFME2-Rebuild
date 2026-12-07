// cl: /O1
#include "WW3D2/BFME2MotionChannel.h"
#include "WWLib/chunkio.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001A465B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001A465B size=17 name=??0BFME2MotionChannel@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
BFME2MotionChannel::BFME2MotionChannel()
	: Type(-1), Pivot(-1)
{
}

// FUNCTION: BFME2 0x001A466C size=7 name=??1BFME2MotionChannel@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
BFME2MotionChannel::~BFME2MotionChannel()
{
}

// FUNCTION: BFME2 0x001A46B4 size=264 name=?Load_BFME2MotionChannel@@YAPAVBFME2MotionChannel@@AAVChunkLoadClass@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
BFME2MotionChannel *Load_BFME2MotionChannel(ChunkLoadClass &chunk)
{
	BFME2MotionChannelHeader header;

	if (chunk.Read(&header, 8) != 8) {
		return 0;
	}
	if (header.Flags != 0) {
		return 0;
	}

	BFME2MotionChannel *channel = 0;
	switch (header.Encoding) {
	case 0:
		channel = new BFME2Encoding0MotionChannel;
		break;
	case 1:
		channel = new BFME2Encoding1MotionChannel;
		break;
	case 2:
		channel = new BFME2Encoding2MotionChannel;
		break;
	}

	if (channel != 0) {
		channel->Type = header.Type;
		channel->Pivot = header.Pivot;
		channel->Count = header.Count;
		channel->Components = header.Components;
		if (!channel->Load(chunk)) {
			::delete channel;
			return 0;
		}
	}
	return channel;
}
