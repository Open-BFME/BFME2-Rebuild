#pragma once

#include <vector>

#include "Rva00402F28Item.h"

class Rva00403055
{
public:
	void clearItems();
	void copyItems(const Rva00403055 &other);

private:
	int m_unused0;
	std::vector<Rva00402F28Item *> m_items;
};
