#pragma once

#include "Common/SubsystemInterface.h"
#include "Common/Vector.h"

class INI;

class LibraryMap
{
public:
    AsciiString m_name;
    _STL::vector<AsciiString> m_maps;
};

class PlayerAITypeSet : public SubsystemInterface
{
public:
    PlayerAITypeSet();
    virtual ~PlayerAITypeSet();
    virtual void init() {}
    virtual void reset() {}
    virtual void update() {}

    void rva00215B14(INI *ini);

private:
    _STL::vector<LibraryMap> m_types;
};

extern PlayerAITypeSet *ThePlayerAITypeSet;
