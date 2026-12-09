// Native style layouts follow Transition's proved10-byte prefix.
// ScoreScaleUp parser35D6F9 allocates34; its init proves center24/step2C.
// FullFade ctor35F2B3/update35F241 prove start10/end14/pos18/size20/percent28/state2C.
// CountUp parser35F6E2 allocates40; ctor35F64A/dtor35F694 prove the two strings.
#pragma once
#include "GameClient/GameWindowTransitions.h"
#include "Common/ICoord2D.h"
#include "Common/UnicodeString.h"
struct FieldParse;
class Image;
// ReverseSound: no members beyond Transition (retail 0x35D4DB init, 0x35D4E6 update: frames 0..2, 0x35D512 skip).
class ReverseSoundTransition : public Transition {
public:
    ReverseSoundTransition();
    virtual ~ReverseSoundTransition();
    virtual void init(GameWindow *);       // 0x0035D4DB
    virtual void update(int);
    virtual void reverse();
    virtual void draw() {}
    virtual void skip();                   // 0x0035D512
};
// SoundFade: parser allocates 40 bytes; start/end frames at 10/14, channel mask 18,
// keep-volume flag 1C, volume 20, retired flag 24.
class SoundFadeTransition : public Transition {
public:
    SoundFadeTransition();
    virtual ~SoundFadeTransition();
    virtual void init(GameWindow *win);
    virtual void update(int frame);
    virtual void reverse();
    virtual void draw();
    virtual void unknownTransitionSlot5();
    virtual void skip();
    void useEndFrameAsFrameLength() { m_frameLength = m_endFrame; }
    static const FieldParse m_fieldParseTable[];
protected:
    int m_startFrame;
    int m_endFrame;
    int m_channelMask;
    bool m_keepVolume;
    float m_volume;
    bool m_retired;
};
typedef char SoundFadeTransitionSizeCheck[sizeof(SoundFadeTransition)==0x28 ? 1 : -1];
class ScoreScaleUpTransition : public Transition {
public:
    ScoreScaleUpTransition();
    virtual ~ScoreScaleUpTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    ICoord2D m_pos,m_size; //10,18
    int m_drawState; //20
    ICoord2D m_center,m_incrementSize; //24,2C
};
class FullFadeTransition : public Transition {
public:
    FullFadeTransition();
    virtual ~FullFadeTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    int m_startFrame,m_endFrame; //10,14
    ICoord2D m_pos,m_size; //18,20
    float m_percent; //28
    int m_drawState; //2C
};
class CountUpTransition : public Transition {
public:
    CountUpTransition();
    virtual ~CountUpTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw() {}
    virtual void skip();
protected:
    int m_startFrame,m_endFrame; //10,14
    ICoord2D m_pos,m_size; //18,20
    int m_drawState; //28
    UnicodeString m_fullText,m_partialText; //2C,30
    int m_intValue,m_currentValue,m_countState; //34,38,3C
};
typedef char ScoreScaleUpTransitionSize[sizeof(ScoreScaleUpTransition)==0x34?1:-1];
typedef char FullFadeTransitionSize[sizeof(FullFadeTransition)==0x30?1:-1];
typedef char CountUpTransitionSize[sizeof(CountUpTransition)==0x40?1:-1];
// Arrow factory35D7ED allocates38; update35D75D uses state30.
class Image;
struct FieldParse;
class ControlBarArrowTransition : public Transition {
public:
    virtual ~ControlBarArrowTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    ICoord2D m_pos,m_incrementPos,m_size; //10,18,20
    float m_percent,m_fadePercent; //28,2C
    int m_drawState; //30
    const Image *m_arrowImage; //34
};
// Small-scale init35DBF3 and update35DA10 establish the grow-window layout.
class MainMenuSmallScaleDownTransition : public Transition {
public:
    virtual ~MainMenuSmallScaleDownTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    ICoord2D m_pos,m_size; //10,18
    int m_drawState; //20
    ICoord2D m_growPos,m_growSize,m_incrementSize; //24,2C,34
    GameWindow *m_growWin; //3C
};
// Medium ctor35DE55/init35DF18/update35DD08 establish this48-byte variant.
class MainMenuMediumScaleUpTransition : public Transition {
public:
    MainMenuMediumScaleUpTransition();
    virtual ~MainMenuMediumScaleUpTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    int m_startFrame,m_endFrame; //10,14
    ICoord2D m_pos,m_size; //18,20
    int m_drawState; //28
    ICoord2D m_growPos,m_growSize,m_incrementSize; //2C,34,3C
    GameWindow *m_growWin; //44
};
// Scale-up with a marker window: end frame 5 (ctor), growPos/growSize/increment at 2C..48, marker window at 4C.
class MainMenuScaleUpTransition : public Transition {
public:
    virtual ~MainMenuScaleUpTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    int m_startFrame,m_endFrame; //10,14
    ICoord2D m_pos,m_size; //18,20
    int m_drawState; //28
    ICoord2D m_growPos,m_growSize,m_incrementPos,m_incrementSize; //2C,34,3C,44
    GameWindow *m_growWin; //4C
};
typedef char MainMenuScaleUpTransitionSize[sizeof(MainMenuScaleUpTransition)==0x50?1:-1];
// Nine-step fade: ctor base 1DBAA4 writes end 10 and drawState -1; window+0x48 is the draw image.
class FadeTransition : public Transition {
public:
    virtual ~FadeTransition();
    virtual void update(int);
    virtual void draw();
    virtual void skip();
protected:
    ICoord2D m_pos,m_size; //10,18
    int m_drawState; //20
};
typedef char FadeTransitionSize[sizeof(FadeTransition)==0x24?1:-1];
// ButtonFlash: Flash's layout plus the gradient image init looks up.
class ButtonFlashTransition : public Transition {
public:
    virtual ~ButtonFlashTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void draw();
    virtual void skip();
protected:
    ICoord2D m_pos,m_size; //10,18
    int m_drawState; //20
    const Image *m_gradient; //24
};
typedef char ButtonFlashTransitionSize[sizeof(ButtonFlashTransition)==0x28?1:-1];
// Flash: same 24-byte layout as FadeTransition (pos10, size18, drawState20); frames 0..8.
class FlashTransition : public Transition {
public:
    virtual ~FlashTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void draw();
    virtual void skip();
protected:
    ICoord2D m_pos,m_size; //10,18
    int m_drawState; //20
};
typedef char FlashTransitionSize[sizeof(FlashTransition)==0x24?1:-1];
// ScreenFade: fills the transition handler's screen rectangle with a colour whose alpha ramps with the frame; the
// colour channels are stored both as floats (30..38) and as the packed bytes (3C..3E) init derives from them.
class ScreenFadeTransition : public Transition {
public:
    ScreenFadeTransition();
    virtual ~ScreenFadeTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    int m_startFrame,m_endFrame; //10,14
    ICoord2D m_pos,m_size; //18,20
    float m_percent; //28
    int m_drawState; //2C
    float m_red,m_green,m_blue; //30,34,38
    unsigned char m_redByte,m_greenByte,m_blueByte; //3C,3D,3E
};
typedef char ScreenFadeTransitionSize[sizeof(ScreenFadeTransition)==0x40?1:-1];
typedef char ControlBarArrowTransitionSize[sizeof(ControlBarArrowTransition)==0x38?1:-1];
typedef char MainMenuSmallScaleDownTransitionSize[sizeof(MainMenuSmallScaleDownTransition)==0x40?1:-1];
typedef char MainMenuMediumScaleUpTransitionSize[sizeof(MainMenuMediumScaleUpTransition)==0x48?1:-1];

// TextType: types its window's static text one character per frame (retail 0x0035FDCA init, 0x0035FE72 update, 0x0035FF1D draw,
// 0x0035FB6A drawTypeText). Layout from those bodies: start/end frame 10/14, pos 18, size 20, state 28, the whole text 2C, the
// text typed so far 30, the display string 34.
class DisplayString;
class TextTypeTransition : public Transition {
public:
    TextTypeTransition();
    virtual ~TextTypeTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
protected:
    int m_startFrame,m_endFrame; //10,14
    ICoord2D m_pos,m_size; //18,20
    int m_drawState; //28
    UnicodeString m_fullText,m_partialText; //2C,30
    DisplayString *m_dStr; //34
};
typedef char TextTypeTransitionSize[sizeof(TextTypeTransition)==0x38?1:-1];
class Image;
struct FieldParse;
// ImageFade parser allocates34 and its init/draw prove FullFade's layout plus the image at30.
class ImageFadeTransition : public Transition {
public:
    ImageFadeTransition();
    virtual ~ImageFadeTransition();
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw();
    virtual void skip();
    void useEndFrameAsFrameLength() { m_frameLength = m_endFrame; }
    static const FieldParse m_fieldParseTable[];
protected:
    int m_startFrame,m_endFrame; //10,14
    ICoord2D m_pos,m_size; //18,20
    float m_percent; //28
    int m_drawState; //2C
    Image *m_image; //30
};
typedef char ImageFadeTransitionSize[sizeof(ImageFadeTransition)==0x34?1:-1];

// FreezePostLoadSounds: no Zero Hour counterpart. Frames 0..30 from the constructor; while running it holds the
// audio manager's deferred audio starts and releases them on the final frame.
struct FieldParse;
class FreezePostLoadSoundsTransition : public Transition {
public:
    FreezePostLoadSoundsTransition()
    {
        m_startFrame = 0;
        m_endFrame = 30;
        m_frameLength = 30;
        m_fadeInUnfrozenSounds = true;
        m_hasFrozenSounds = false;
    }
    virtual ~FreezePostLoadSoundsTransition() {}
    virtual void init(GameWindow *);
    virtual void update(int);
    virtual void reverse();
    virtual void draw() {}
    virtual void skip();
    void useEndFrameAsFrameLength() { m_frameLength = m_endFrame; }
    static const FieldParse m_fieldParseTable[];
protected:
    int m_startFrame,m_endFrame; //10,14
    bool m_fadeInUnfrozenSounds,m_hasFrozenSounds; //18,19
};
typedef char FreezePostLoadSoundsTransitionSize[sizeof(FreezePostLoadSoundsTransition)==0x1C?1:-1];
