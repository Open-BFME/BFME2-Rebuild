// Rows of values and labels shown by the statistics screens.
#pragma once

#include <vector>
#include "Common/GameType.h"
#include "Common/UnicodeString.h"

class GameWindow;

struct BfmeStringRecord005DDD40
{
	UnicodeString m_text;
	Int m_value;
	BfmeStringRecord005DDD40(const BfmeStringRecord005DDD40 &other);
};

namespace GameStats
{
	struct Cell
	{
		UnicodeString m_label;
		Real m_value;
	};

	struct Row
	{
		void Init(const char *label, Int columnCount);

		UnicodeString m_label;
		std::vector<Cell> m_cells;
		Real m_maximum;
		Bool m_hasValues;
	};
}

class GameStatsTable
{
public:
	GameStatsTable(UnsignedInt rowCount);
	virtual ~GameStatsTable();
	Bool isRowDirty(UnsignedInt index) const;
	void SetFocusedPlayers(const std::vector<Int> *players);

protected:
	std::vector<GameStats::Row> m_rows;
	GameWindow *m_listBox;
};

namespace GameStats
{
	class Persistent : public GameStatsTable
	{
	public:
		Persistent(Int columnCount);
		virtual ~Persistent();
		void CalculateTotalColumn(Real scale);

	protected:
		Int m_lastColumn;
	};

	typedef char CellSizeCheck[sizeof(Cell) == 0x8 ? 1 : -1];
	typedef char RowSizeCheck[sizeof(Row) == 0x18 ? 1 : -1];
	typedef char PersistentSizeCheck[sizeof(Persistent) == 0x18 ? 1 : -1];
}
typedef char GameStatsTableSizeCheck[sizeof(GameStatsTable) == 0x14 ? 1 : -1];
