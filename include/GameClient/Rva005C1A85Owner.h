#pragma once
#ifndef BFME2_RVA005C1A85OWNER_H
#define BFME2_RVA005C1A85OWNER_H

class StatsReportTarget;

class Rva005C1A85Owner {
public:
	void rva005C1A85();

private:
	char m_pad[0x2C];
	StatsReportTarget *m_target;
};

#endif
