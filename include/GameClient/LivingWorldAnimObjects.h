#pragma once

#include "Common/AsciiString.h"

struct FieldParse;
class Rva003FD789;

// Keeps the living-world animation objects by name.
class Rva0021294A
{
public:
	Rva003FD789 *rva0021294A(const AsciiString &name);	// finds or makes the named object
};

extern Rva0021294A *TheLivingWorldAnimObjectStore;
extern const FieldParse TheLivingWorldAnimObjectFieldParseTable[];
