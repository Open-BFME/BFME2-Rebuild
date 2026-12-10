// The window layout whose ledger identity is BfmeQuickMatchScreenBase. It has
// the WindowLayout record: the constructor names the layout EmptyLayout and
// clears the window links and callbacks. Slot 1 is the deleting entry.
#pragma once

#include "Common/AsciiString.h"
#include "GameClient/WindowLayout.h"

class BfmeQuickMatchScreenBase {
public:
  BfmeQuickMatchScreenBase();
  virtual void runInit(void *);
  virtual void unknownSlot1();
  virtual void runUpdate(void *);
  virtual void runShutdown(void *);
  virtual void rva00538AB0(bool hidden);
  virtual void bringForward(void);
  virtual void addWindow(GameWindow *);
  virtual void removeWindow(GameWindow *);
  virtual void rva00538ADC();
  AsciiString m_filename; // +0x04
  GameWindow *m_windowList; // +0x08
  GameWindow *m_windowTail; // +0x0C
  int m_windowCount; // +0x10
  bool m_hidden; // +0x14
  WindowLayoutFunc m_init; // +0x18
  WindowLayoutFunc m_update; // +0x1C
  WindowLayoutFunc m_shutdown; // +0x20
private:
  void bfmeAttach(void *data); // copies the script layout record into this layout
};

typedef char BfmeQuickMatchScreenBaseSizeCheck[sizeof(BfmeQuickMatchScreenBase) == 0x24 ? 1 : -1];
