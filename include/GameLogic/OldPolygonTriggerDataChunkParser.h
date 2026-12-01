#pragma once
#ifndef BFME2_OLDPOLYGONTRIGGERDATACHUNKPARSER_H
#define BFME2_OLDPOLYGONTRIGGERDATACHUNKPARSER_H

#include "Common/DataChunk.h"

class PolygonAreaList;

struct OldPolygonTriggerRecord
{
	Int m_id;
	char m_names[8];
	Bool m_isRiver;
};

class OldPolygonTriggerLinkedChild
{
public:
	virtual void firstSlot();
	virtual void secondSlot();
};

class OldPolygonTriggerLinkedOwner
{
public:
	void forwardToSecondary();
	void forwardToPrimary();

private:
	char m_padding[12];
	OldPolygonTriggerLinkedChild *m_primary;
	char m_padding2[8];
	OldPolygonTriggerLinkedChild *m_secondary;
};

class OldPolygonTriggerDataChunkParserBase
{
public:
	class Impl
	{
	public:
		bool parsePolygonTriggersChunkImpl(DataChunkInput &file, const DataChunkInfo *info);
		bool parseWaterAreasChunkImpl(DataChunkInput &file, const DataChunkInfo *info);
	};

	virtual bool parsePolygonTriggersChunk(DataChunkInput &file, const DataChunkInfo *info);
	virtual bool parseWaterAreasChunk(DataChunkInput &file, const DataChunkInfo *info);

protected:
	Impl *m_impl;
};

void addOldWaterArea(OldPolygonTriggerRecord *record, PolygonAreaList *waterAreas);
void addOldRiverArea(OldPolygonTriggerRecord *record, PolygonAreaList *rivers);
void addOldPolygonArea(OldPolygonTriggerRecord *record, PolygonAreaList *waterAreas, PolygonAreaList *rivers);

#endif
