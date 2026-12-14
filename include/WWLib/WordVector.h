#pragma once

#include <vector>

namespace _STL
{
	template <> unsigned short *vector<unsigned short>::erase(unsigned short *first, unsigned short *last);
	template <> void vector<unsigned short>::_M_fill_insert(unsigned short *position, unsigned count, const unsigned short &value);
}

class BfmeWordVec : public _STL::vector<unsigned short>
{
public:
	void resize(unsigned n, unsigned short value);
	void resize(unsigned n);
};
