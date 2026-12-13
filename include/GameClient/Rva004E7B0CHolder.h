#pragma once
#ifndef BFME2_RVA004E7B0CHOLDER_H
#define BFME2_RVA004E7B0CHOLDER_H

#include "Common/AsciiString.h"

class ResourceEntryOwner;

class Rva004E7B0CHolder {
public:
	void rva004E7D16(const AsciiString &name);
	void rva004E7D1D();

private:
	ResourceEntryOwner *m_owner;
};

#endif
