#pragma once
typedef void (*GameWinMsgBoxFunc)();
class UnicodeString;
void MessageBoxOk(UnicodeString title, UnicodeString message, GameWinMsgBoxFunc okCallback);	// 0x0044C0A8
void MessageBoxOkCancel(UnicodeString title, UnicodeString message, GameWinMsgBoxFunc okCallback, GameWinMsgBoxFunc cancelCallback);	// 0x0044C146
void MessageBoxYesNo(UnicodeString title, UnicodeString message, GameWinMsgBoxFunc yesCallback, GameWinMsgBoxFunc noCallback);	// 0x0044BFE9
void GSMessageBoxOk(UnicodeString title, UnicodeString message, GameWinMsgBoxFunc okCallback);
void GSMessageBoxYesNo(UnicodeString title, UnicodeString message, GameWinMsgBoxFunc yesCallback, GameWinMsgBoxFunc noCallback);
enum { MSG_BOX_YES=1, MSG_BOX_NO=2, MSG_BOX_CANCEL=4, MSG_BOX_OK=8 };
// gogoMessageBox2C263A allocates16 bytes and writes callbacks in native
// order cancel+C/no+4/ok+8/yes+0. Names and record identity: ZH donor.
struct WindowMessageBoxData {
    GameWinMsgBoxFunc yesCallback, noCallback, okCallback, cancelCallback;
};
