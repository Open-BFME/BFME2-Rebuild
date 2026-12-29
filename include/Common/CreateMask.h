#pragma once
class Rva00346BC0;	// the status mask the setters take, the same four words
struct CreateMask
{
	void orMask(const Rva00346BC0 &other);	// STLport's _Base_bitset<4>::_M_do_or in retail: ORs every word of `other` into this mask
	unsigned int m_bits[4];
};
// SIZE 0x10
