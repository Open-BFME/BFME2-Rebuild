// INIStatsRecord.h: per-run INI statistics record that dumps its fields as one
// comma-separated text row to its output file.
#pragma once
#ifndef BFME2_INISTATSRECORD_H
#define BFME2_INISTATSRECORD_H

#include <stdio.h>
#include "Common/AsciiString.h"

// The record's string and counter fields; retail constructs and destroys them out of line.
class INIStatsFields
{
protected:
	AsciiString m_name0;
	AsciiString m_name1;
	AsciiString m_name2;
	AsciiString m_name3;
	AsciiString m_name4;
	int m_count0;
	int m_count1;
	AsciiString m_name5;
	AsciiString m_name6;
	int m_count2;
	AsciiString m_name7;
	int m_count3;
	int m_count4;
	int m_count5;
	int m_count6;
	AsciiString m_name8;
	int m_count7;
	AsciiString m_name9;
};

class INIStatsRecord : public INIStatsFields
{
public:
	INIStatsRecord(const char *filename);
	void reset();
	void bfmeDump1191();

private:
	FILE *m_file;
public:
	void rva0050C90D();
};

#endif
