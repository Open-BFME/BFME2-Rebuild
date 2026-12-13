// Rva0006E293ByteSetter.h: an object whose flag byte at +0x42 is raised by
// enable. Only that byte is known. Original name not recovered.
#pragma once
#ifndef BFME2_RVA0006E293BYTESETTER_H
#define BFME2_RVA0006E293BYTESETTER_H

class Rva0006E293ByteSetter
{
public:
	void enable(void);

private:
	char m_unknown[0x42];	// +0x0 unrecovered
	bool m_enabled;			// +0x42
};

#endif
