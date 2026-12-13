#pragma once

class LargeGroupAudioGridCell
{
public:
	enum { NUM_OVERLAPPING_CELLS = 8 };

	void initOverlappingCells(LargeGroupAudioGridCell **cells);
	void subtractFromWeight(unsigned short amount);
	void setOverlappedLocking(bool lock);
	void addToWeight(unsigned short amount);

private:
	char m_pad[0x0C];
	LargeGroupAudioGridCell *m_overlappingCells[NUM_OVERLAPPING_CELLS];
	char m_pad2C[0x18];
	unsigned short m_weight;
	unsigned char m_pad46;
	unsigned char m_lockCount : 4;
	unsigned char m_missingNeighbors : 4;
};
