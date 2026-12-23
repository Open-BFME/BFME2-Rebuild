#pragma once
// The ActionScript XML objects. AptXmlNode (vtable 0x00CECCF8, size 0x28) is an AptObject with a pointer to its native
// implementation object at +0x20 and a second word at +0x24 that its constructor clears; AptXml (type id 33,
// vtable 0x00CECD4C) derives from it and releases the implementation object through its slot 10. The implementation
// objects are created by the game-supplied factory gpAptXmlImpl and are deleted through their virtual destructor.
#include "Apt/AptObject.h"

class EAStringC;

class AptXmlObjectImpl
{
public:
    virtual ~AptXmlObjectImpl();
    virtual void Method04();
    virtual void Method08();
    virtual void Method0C();
    virtual void Method10();
    virtual void Method14();
    virtual void Method18();
    virtual void Method1C();
    virtual void Method20();
    virtual void Method24();
    virtual void Method28();
    virtual void Method2C();
    virtual void Method30();
    virtual void Method34();
    virtual void Method38();
    virtual void Method3C();
    virtual void Method40();
    virtual void Method44();
    virtual void Method48();
    virtual void Method4C();
    virtual void Method50();
    virtual void Method54();
    virtual void Method58();
    virtual void Method5C();
    virtual void Method60();
    virtual void Method64();
    virtual void Method68();
    virtual void Method6C();
    virtual int Method70();
    virtual int Method74();
    virtual void Method78();
    virtual void Method7C();
    virtual void Method80(const char *text);
    virtual void Method84();
    virtual void Method88(const char *text);
};

class AptXmlNode : public AptObject
{
public:
    AptXmlNode(AptVirtualFunctionTable_Indices type, AptXmlObjectImpl *impl); // 0x006F1310
    virtual AptValue *objectMemberLookup(AptValue *const self, const EAStringC *const name) const;
    virtual bool objectMemberSet(AptValue *const self, const EAStringC *const name, AptValue *const value);
    virtual void PreDestroy();
    AptXmlObjectImpl *mpImpl; // 0x20
    int mnReserved;           // 0x24 (cleared by the constructor; no reader recovered)
};

class AptXml : public AptXmlNode
{
public:
    explicit AptXml(AptXmlObjectImpl *impl); // 0x006F1E50
    virtual AptValue *objectMemberLookup(AptValue *const self, const EAStringC *const name) const;
    virtual void PreDestroy();
    static AptValue *sMethod_load(AptValue *self, int argc);     // 0x006F1FD0
    static AptValue *sMethod_parseXml(AptValue *self, int argc); // 0x006F2080
};
