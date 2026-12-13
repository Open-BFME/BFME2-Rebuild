#pragma once
#ifndef BFME2_RESOURCEENTRYOWNER_H
#define BFME2_RESOURCEENTRYOWNER_H

#include "Common/AsciiString.h"

class Rva004E7F43;

class ResourceEntryOwner {
public:
	explicit ResourceEntryOwner(Rva004E7F43 *parent);
	~ResourceEntryOwner();
	void setName(const AsciiString &name);
	void release();
	void rva004E7E3A();

private:
	Rva004E7F43 *m_parent;
	int m_refCount;
	AsciiString m_name;
	unsigned long m_tables[7];
};

#endif
