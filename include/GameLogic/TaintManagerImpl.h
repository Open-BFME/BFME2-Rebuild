#pragma once

#include "GameLogic/BfmeTaintManager.h"

struct BfmePointFC
{
	float x;
	float y;
};

struct BfmeCellFC
{
	unsigned char m_level;
	int m_valueA;
	int m_valueB;

	int getValue(int *outValue) const;
};

class TaintManagerImpl
{
public:
	BfmeCellFC *cellAtWorld(float worldX, float worldY) const;
	BfmeCellFC *cellAt(int x, int y);
	int getCellValue(int x, int y, int *outValue);
	int getCellValueAtPoint(const BfmePointFC *point, int *outValue);
	int getCellLevel(int x, int y);
	int getCellLevelAtPoint(const BfmePointFC *point) const;

private:
	float m_originX;
	float m_originY;
	char m_pad08[0x14];
	float m_cellsPerUnit;
	int m_width;
	int m_height;
	BfmeCellFC *m_cells;
	void (*m_callback)(int, int, int);
};
