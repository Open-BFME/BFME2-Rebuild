// CreateAHeroCamera.h: the camera record the create-a-hero screen keeps per hero class (the manager's lookup 0x00219F36
// returns it). Target facts (retail game.dat, RVAs): five start values at
// +0x00, +0x04, +0x08, +0x0C, +0x10 and five end values at +0x18, +0x1C, +0x20, +0x24, +0x28; a fraction below zero stands for
// the default fraction at +0x60 (0x005B01D3 reads it). The five accessors 0x005B0569, 0x005B0588, 0x005B05A8, 0x005B05C8 and
// 0x005B05E8 interpolate one parameter pair each through 0x005B01D3; AptMyHero::rva005B04B6's camera refresh uses the first two
// as pitch and zoom.
#pragma once
#ifndef BFME2_CREATEAHEROCAMERA_H
#define BFME2_CREATEAHEROCAMERA_H

class CreateAHeroCamera
{
public:
	// 0x002195E6: the default views (the first, second and third start sets are equal, as are the ends of all but the first)
	CreateAHeroCamera()
	{
		setView(m_start, 0.3f, 0.2f, 50.0f, 30.0f, 0.0f);
		setView(m_end, 0.4f, 0.3f, 70.0f, 50.0f, 0.0f);
		setView(m_start2, 0.3f, 0.2f, 50.0f, 30.0f, 0.0f);
		setView(m_start3, 0.3f, 0.2f, 50.0f, 30.0f, 0.0f);
		m_locationIndex = 0;
		m_defaultFraction = 0.5f;
		m_gap0x64 = 0.0f;
	}
	static void setView(float *view, float a, float b, float c, float d, float e)
	{
		view[0] = a; view[1] = b; view[2] = c; view[3] = d; view[4] = e;
	}
	float lerp(float startValue, float endValue, float fraction);	// 0x005B01D3 (no source row of its own): fraction below zero becomes m_defaultFraction
	float lerpParameter0(float fraction);	// 0x005B0569
	float lerpParameter1(float fraction);	// 0x005B0588 (the zoom)
	float lerpParameter2(float fraction);	// 0x005B05A8
	float lerpParameter3(float fraction);	// 0x005B05C8
	float lerpParameter4(float fraction);	// 0x005B05E8

	float m_start[5];						// +0x00
	unsigned char m_gap0x14[0x4];			// +0x14
	float m_end[5];							// +0x18
	unsigned char m_gap0x2C[0x4];			// +0x2C
	float m_start2[5];						// +0x30 (a second start set; the constructor fills it like m_start)
	unsigned char m_gap0x44[0x4];			// +0x44
	float m_start3[5];						// +0x48 (a third start set)
	unsigned char m_gap0x5C[0x4];			// +0x5C
	float m_defaultFraction;				// +0x60
	float m_gap0x64;						// +0x64
	int m_locationIndex;					// +0x68 (AptMyHero::SwitchToPendingHero looks up its object-info record)
};

#endif
