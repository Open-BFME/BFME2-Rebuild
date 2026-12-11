#pragma once

#include "debug/DebugCmdInterface.h"

class GameDebugCommands : public DebugCmdInterface
{
public:
    virtual bool Execute(Debug &debug, const char *command, CommandMode mode,
        unsigned int count, const char *const *args);
    virtual void Delete();
};
