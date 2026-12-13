#pragma once
#include "GameClient/GameWindow.h"
// Target GameWindow ctor313847 copies this record's bounds and callbacks;
// winCreate2C2533 and W3D factories8FCE3..8FFFD use allocator+18/instance+30.
// The record is 34 bytes. Class/member names describe these roles; original record spelling
// is unknown. Callback ABI is independently used by the GameWindow methods.
struct GameWindowCreationData
{
    GameWindowCreationData() : parent(0), status(0), x(0), y(0), width(0), height(0), allocator(0), system(0), input(0), draw(0), tooltip(0), callback(0), instance(0) {}
    GameWindow *parent; // 0
    unsigned int status; // 4
    int x, y, width, height; // 8..14
    GameWindowFactory allocator; // 18
    GameWindowInputFunc system; // 1C
    GameWindowInputFunc input; // 20
    GameWindowDrawFunc draw; // 24
    GameWindowTooltipFunc tooltip; // 28
    GameWindowCallback callback; // 2C
    WinInstanceData *instance; // 30
};
typedef char GameWindowCreationDataSize[sizeof(GameWindowCreationData)==0x34?1:-1];