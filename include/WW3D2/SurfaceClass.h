// 0x00116600 stores the interface pointer and takes a COM reference.
// Get_Description 0x00116620 calls the Direct3D 9 surface's byte slot 0x30.
#pragma once

#include "WW3D2/ww3dformat.h"

struct IDirect3DSurface9;
enum _D3DPOOL;

class SurfaceClass
{
public:
	struct SurfaceDescription
	{
		unsigned Format;	// Direct3D format token
		unsigned Width;
		unsigned Height;
	};

	SurfaceClass() : m_surface(0) {}	// the trivial constructor is shared with other one-pointer classes
	SurfaceClass(unsigned width, unsigned height, WW3DFormat format, _D3DPOOL pool);
	explicit SurfaceClass(IDirect3DSurface9 *surface);
	SurfaceClass(const SurfaceClass &other);
	~SurfaceClass();
	SurfaceClass &operator=(const SurfaceClass &other);
	inline void Release();

	void Get_Description(SurfaceDescription &description);
	IDirect3DSurface9 *Peek_Surface() const { return m_surface; }
	unsigned char *Lock(int *pitch, int left, int top, int right, int bottom);
	void Unlock();
	unsigned GetSurfaceMemoryUsage() const;
	void DrawPixel(unsigned x, unsigned y, unsigned color);
	void TintSurface(float red, float green, float blue);
	void rva00116D10(unsigned x, unsigned y, unsigned char alpha);

private:
	IDirect3DSurface9 *m_surface;
};

typedef char SurfaceClassSize[(sizeof(SurfaceClass) == 4) ? 1 : -1];
