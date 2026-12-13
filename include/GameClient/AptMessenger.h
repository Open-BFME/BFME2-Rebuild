// The in-game messenger screen and its chat lists.
#pragma once

#include <utility>
#include <vector>
#include "Common/UnicodeString.h"
#include "GameClient/BfmeAptGameWindow.h"

class Coord2D;

// A line for a chat list: the text and the colour it is drawn in.
struct ChatWindowsInGameParam
{
  UnicodeString m_text;	// +0x0
  int m_color;	// +0x4
};

class ChatWindowsInGame {
public:
  virtual void vslot00(int, const ChatWindowsInGameParam *);
  virtual void vslot01(int tab);
  virtual ~ChatWindowsInGame();
  virtual bool PopulatePlayerList();
  virtual void vslot04(int, int);
  void rva005B000C(); // 0x005B000C: the list's send button
  void rva005AFC21(class GameWindow *window); // 0x005AFC21: binds the chat window (the map holds it on the placeholder class Rva005AFC21Class)
  void rva005AFC4C(class GameWindow *window); // 0x005AFC4C: binds the player list (the map holds it on the placeholder class Rva005AFC4CClass)
  void rva005AFD43(class GameWindow *entry, const class UnicodeString &text); // 0x005AFD43: shows the text in the list's entry window
  bool rva005AFC92(); // 0x005AFC92: the list's handler for the selected tab
  bool rva005AFCB4(bool); // 0x005AFCB4
  void rva005AFCFF(); // 0x005AFCFF
  bool rva005AFD2E(); // 0x005AFD2E
  bool rva005B00C8(int, unsigned int, unsigned int); // 0x005B00C8: the list's window message handler
  int rva005AFEF7(void *ids, void *names); // 0x005AFEF7: collects the selected players (a vector of ids and a vector of names)

  unsigned int m_listId;		// +0x4
  class GameWindow *m_tabButton;		// +0x8
  class GameWindow *m_chatWindow;		// +0xC
  class GameWindow *m_playerList;		// +0x10
  int m_lastPopulateTime;		// +0x14
};
class AptMessenger : public _bfme_AptGameWindow
{
public:
	AptMessenger(void *creationData);
	virtual ~AptMessenger();

	virtual WindowMsgHandledType input(unsigned int message, unsigned int key, unsigned int state);
	virtual WindowMsgHandledType system(unsigned int message, unsigned int data1, unsigned int data2);
	virtual int tooltip(WinInstanceData *instance, unsigned int message);
	virtual int invokeCallback();
	virtual GameWindowFactory getWindowFactory();

	virtual bool vslot11();
	virtual void createChatWindows();
	virtual void destroyChatWindows();
	virtual void vslot14();
	virtual bool vslot15() const;
	virtual ChatWindowsInGame *CreateChatWindow(int tab) = 0;

	static void OnMessengerBttn(const char *);
	static void OpenScreen();
	static void IsOpen(int, char *, bool);
	void rva005AE886();
	void rva005AE990();
	void rva005AE90F();
	void rva005AEA3E();
	void rva005AEBD3();
	void rva00511CE6();
	int rva00511E6D();
	int rva00511990(int message, unsigned int data1, unsigned int data2);
	void OnBttn_0(const char *);
	void OnBttn_1(const char *);
	void OnInitialized(const char *);
	void GameWindowSize(const Coord2D *position, const Coord2D *size, void *, void *);
	void OnButtonSend(const char *);
	void InitGadgets(const char *name, void *, GameWindow *window);
	void GetSelectedPlayers(int listIndex, int ids, int names);

	enum State
	{
		UNINITIALIZED,
		INITIALIZED,
		CLOSE_REQUESTED
	};
	State m_state;
	std::vector<ChatWindowsInGame *> m_lists;
	std::vector<std::pair<const AsciiString, char> > m_tabLabels;
	GameWindow *m_textEntry;
	bool m_refresh;
	bool m_tabFlag;
};

typedef char AptMessengerSizeCheck[sizeof(AptMessenger) == 0x2A0 ? 1 : -1];

extern int g_Va00E046BC;
extern AptMessenger *g_aptMessenger;
