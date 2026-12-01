#pragma once
#ifndef BFME2_FESL_DEBUG_H
#define BFME2_FESL_DEBUG_H

struct Rva007EB810Diag
{
	virtual void destroy();
	virtual void print(const char *text);
	virtual void printf(int level, const char *format, ...);
	virtual int assertFailed(const char *expression, const char *file, int line);
};

Rva007EB810Diag *Rva007EB810Get();

#endif
