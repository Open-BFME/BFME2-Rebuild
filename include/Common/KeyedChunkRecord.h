#pragma once

#include "Common/DataChunk.h"
#include "GameClient/CameraAnimationFrameData.h"
#include <vector>

class Rva0053FB91
{
public:
    bool rva0053FB91(DataChunkInput *file, DataChunkInfo *info);

private:
    Rva005C702D m_header;
    Real m_values[8];
};

class Rva0053FBFE
{
public:
    void rva0053FBFE(DataChunkOutput *file);

private:
    Rva005C706A m_header;
    Real m_values[8];
};

struct KeyedChunkRecord
{
    Int m_key;
    Rva0053FBFE m_value;
};

class Rva0053FF1D
{
public:
    void rva0053FF1D(DataChunkOutput *file);

private:
    Int m_unknown[4];
    std::vector<KeyedChunkRecord> m_entries;
};

class Rva0053F8E5DwordCounter
{
public:
    void inc();
};

struct Rva0053FCD7Element
{
    int m_data[10];
};

struct Rva0053FCEACursor
{
    Rva0053FCD7Element *m_current;
};

class Rva0053FC81
{
public:
    Rva0053FC81 *rva0053FC81(Rva0053F8E5DwordCounter *counter);

private:
    Rva0053F8E5DwordCounter *m_counter;
};

struct Rva0053FC99Src
{
    Rva0053F8E5DwordCounter *m_counter;
};

class Rva0053FC99
{
public:
    Rva0053FC99 *rva0053FC99(Rva0053FC99Src *src);

private:
    Rva0053F8E5DwordCounter *m_counter;
};

class Rva0053FCBFDivAvgField
{
public:
    int get() const;

private:
    Rva0053FCD7Element *m_begin;
    Rva0053FCD7Element *m_end;
    Rva0053FCD7Element *m_capacityEnd;
};

class Rva0053FCCBImulAddField
{
public:
    int get(int index) const;

private:
    Rva0053FCD7Element *m_begin;
};
