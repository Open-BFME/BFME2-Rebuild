#pragma once

namespace StrategicHUD {

class BattlePromptMovieClip {
public:
  class Impl {
  public:
    class Listener {
    public:
      virtual void OnClosed();
      virtual void OnOpened();
      virtual void OnAutoResolve();
      virtual void OnRealTime();
      virtual void OnRetreat();
    };
    void OnOpen(const char *);
    void OnClosed(const char *);
    void OnAutoResolveButtonClicked(const char *);
    void OnRealTimeButtonClicked(const char *);
    void OnRetreatButtonClicked(const char *);
    Listener *m_listener;
    int m_pad[5];
    int m_state;
  };
};

}
