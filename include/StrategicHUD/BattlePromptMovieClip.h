#pragma once

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD {

// The battle prompt owns its Impl. Its first five slots are pure and are
// told when the prompt opens or closes and which button was pressed.
class BattlePromptMovieClip {
public:
  class Impl;

  virtual void OnClosed() = 0;
  virtual void OnOpened() = 0;
  virtual void OnAutoResolve() = 0;
  virtual void OnRealTime() = 0;
  virtual void OnRetreat() = 0;
  virtual ~BattlePromptMovieClip();

  void SetAutoResolveButtonEnabled(bool enabled);
  void SetRealTimeButtonEnabled(bool enabled);
  void SetRetreatButtonEnabled(bool enabled);
  void SetRegionName(const UnicodeString &name);

private:
  Impl *m_impl; // +0x04, owned
};

class BattlePromptMovieClip::Impl {
public:
  void OnOpen(const char *);
  void OnClosed(const char *);
  void OnAutoResolveButtonClicked(const char *);
  void OnRealTimeButtonClicked(const char *);
  void OnRetreatButtonClicked(const char *);
  void SetAutoResolveButtonEnabled(bool enabled);
  void SetRealTimeButtonEnabled(bool enabled);
  void SetRetreatButtonEnabled(bool enabled);
  void FadeOut();
  void SetRegionNameString(const UnicodeString &name);
  void SetRegionName(const UnicodeString &name);

  BattlePromptMovieClip *m_owner; // +0x00
  int m_level;                    // +0x04
  AsciiString m_name;             // +0x08
  AptCommandMapAdder m_commands;  // +0x0C
  int m_state;                    // +0x18, 0 closed, 1 open, 2 fading out, 3 faded out
  UnicodeString m_regionName;     // +0x1C
  // +0x20: the ally and enemy lists, their tab clips and their page vectors,
  // each followed by the current page index (-1 when none).
  unsigned char m_sides[0x40];
  bool m_autoResolveEnabled;      // +0x60
  bool m_realTimeEnabled;         // +0x61
  bool m_retreatEnabled;          // +0x62
};

typedef char BattlePromptMovieClip_size[(sizeof(BattlePromptMovieClip) == 8) ? 1 : -1];
typedef char BattlePromptMovieClip_Impl_size[(sizeof(BattlePromptMovieClip::Impl) == 0x64) ? 1 : -1];

}
