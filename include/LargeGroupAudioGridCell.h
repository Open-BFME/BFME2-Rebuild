#pragma once

class LargeGroupAudioGridCell
{
public:
	void subtractFromWeight(unsigned short amount);
	void addToWeight(unsigned short amount);

private:
	char m_pad[0x44];
	unsigned short m_weight;
};
