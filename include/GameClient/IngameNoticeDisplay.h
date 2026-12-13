#pragma once
#include <stddef.h>
#include "Common/UnicodeString.h"
#include "Common/SubsystemInterface.h"
#include <vector>

class DisplayString;
struct NoticeLineInputView;
class IngameNoticeDisplay : public SubsystemInterface {
public:
  void AddWord(NoticeLineInputView *line, int spaces, const UnicodeString &word);
  void rva004E5CCB(NoticeLineInputView *line);

  virtual ~IngameNoticeDisplay();
  virtual void init(void);
  virtual void reset(void);
  virtual void update(void);
};
struct NoticeLineInputView
{
  int maxWidth;
  int center;
  _STL::vector<int> *offsets;
  DisplayString *display;
  UnicodeString text;
  int width;
};

typedef char NoticeLineTextOffset[offsetof(NoticeLineInputView, text) == 16 ? 1 : -1];
typedef char NoticeLineWidthOffset[offsetof(NoticeLineInputView, width) == 20 ? 1 : -1];
