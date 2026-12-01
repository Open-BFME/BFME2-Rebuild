#pragma once

class AptInGameSideCommandBar
{
public:
    class Impl
    {
    public:
        void OnFadeInComplete(const char* name);
        void OnFadeOutComplete(const char* name);
        void OnUnloaded(const char* name);
        void Update();
        void reset();

        char m_pad[0x14];
        int m_state;
        int m_pad2;
        int m_pad3;
        int m_fadeValue;
    };

    void Update();

    Impl* m_impl;
};
