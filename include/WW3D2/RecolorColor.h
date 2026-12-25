// RecolorColor.h: the house colour a render object is recoloured with. SIZE 0x10.
// Layout from the default constructor 0x0006331F and the member copy 0x0013101E.
#pragma once
#ifndef BFME2_RECOLORCOLOR_H
#define BFME2_RECOLORCOLOR_H

class RecolorColor
{
public:
	unsigned int m_mode : 3;
	unsigned int m_unk0_3 : 27;
	unsigned int m_unk0_30 : 1;
	int m_color;	// +0x04
	int m_unk8;	// +0x08
	int m_unkC;	// +0x0C
};

#endif
