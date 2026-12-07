// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0006E2B5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/Vector3.h"
#include <math.h>
#include "Rva0006E2B5ByteSlot.h"
#include "Rva0006E52A.h"
#include "Rva0006E567.h"

static __forceinline float ColorMax(float a, float b) { return (a > b) ? a : b; }
static __forceinline float ColorMin(float a, float b) { return (a < b) ? a : b; }

// FUNCTION: BFME2 0x0006E2B5 size=13 name=?set@Rva0006E2B5ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0006E2B5ByteSlot::set(unsigned char value)
{
	m_value = value;
}
// FUNCTION: BFME2 0x0006E2C2 size=277 name=?RGB_To_HSV@@YAXAAVVector3@@ABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void RGB_To_HSV(Vector3 &hsv, const Vector3 &rgb)
{
	float max = ColorMax(rgb.X, rgb.Y);
	max = ColorMax(max, rgb.Z);
	float min = ColorMin(rgb.X, rgb.Y);
	min = ColorMin(min, rgb.Z);

	hsv.Z = max;
	hsv.Y = (max != 0.0f) ? ((max - min) / max) : 0.0f;
	if (hsv.Y == 0.0f)
		hsv.X = -1.0f;
	else
	{
		float delta = max - min;
		if (rgb.X == max)
			hsv.X = (rgb.Y - rgb.Z) / delta;
		else if (rgb.Y == max)
			hsv.X = 2.0f + (rgb.Z - rgb.X) / delta;
		else if (rgb.Z == max)
			hsv.X = 4.0f + (rgb.X - rgb.Y) / delta;
		hsv.X *= 60.0f;
		if (hsv.X < 0.0f)
			hsv.X += 360.0f;
	}
}
// FUNCTION: BFME2 0x0006E3D7 size=321 name=?HSV_To_RGB@@YAXAAVVector3@@ABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void HSV_To_RGB(Vector3 &rgb, const Vector3 &hsv)
{
	float h = hsv.X;
	float s = hsv.Y;
	float v = hsv.Z;

	if (hsv.Y == 0.0f)
	{
		rgb.Set(v, v, v);
	}
	else
	{
		float f, p, q, t;
		int i;

		if (h == 360.0f)
			h = 0.0f;

		h /= 60.0f;
		i = floorf(h);
		f = h - i;
		p = v * (1.0f - s);
		q = v * (1.0f - (s * f));
		t = v * (1.0f - (s * (1.0f - f)));
		switch (i)
		{
		case 0: rgb.Set(v, t, p); break;
		case 1: rgb.Set(q, v, p); break;
		case 2: rgb.Set(p, v, t); break;
		case 3: rgb.Set(p, q, v); break;
		case 4: rgb.Set(t, p, v); break;
		case 5: rgb.Set(v, p, q); break;
		}
	}
}
// FUNCTION: BFME2 0x0006E52A size=61 name=?rva0006E52A@Rva0006E52A@@QAEXPAVRva0006E52AObj@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0006E52A::rva0006E52A(Rva0006E52AObj *obj, int index)
{
	if (m_count < index + 1)
		m_count = index + 1;
	if (obj)
		obj->addRef();
	if (m_slots[index])
		m_slots[index]->release();
	m_slots[index] = obj;
}
// FUNCTION: BFME2 0x0006E567 size=57 name=?rva0006E567@Rva0006E567@@QAEXPAVRva0006E567Obj@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0006E567::rva0006E567(Rva0006E567Obj *obj, int index)
{
	if (m_count >= index + 1)
	{
		if (obj)
			obj->addRef();
		if (m_slots[index])
			m_slots[index]->release();
		m_slots[index] = obj;
	}
}
