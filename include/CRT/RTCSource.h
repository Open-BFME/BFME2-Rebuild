#ifndef CRT_RTC_SOURCE_H
#define CRT_RTC_SOURCE_H

#include <windows.h>

struct ImageInfo
{
    DWORD reserved;
    DWORD base;
    DWORD size;
    HMODULE module;
    IMAGE_NT_HEADERS *headers;
    IMAGE_SECTION_HEADER *sections;
    char *name;
    ImageInfo *next;
};

ImageInfo *GetImageInfo(unsigned long address);

int __stdcall Win95IsDebuggerPresent();

#endif
