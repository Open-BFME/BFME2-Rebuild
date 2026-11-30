#pragma once
class Object;
class ThingTemplate;
class Rva00373EC6
{
public:
 void rva00374815();
 void markAsDetected(unsigned,int,Object *,bool);
 char m_unk0x00[0x31];
 bool m_31; // 0x31
 unsigned char m_pad32[6];
 int m_disguisedPlayerIndex;
 const ThingTemplate *m_disguiseTemplate;
};
