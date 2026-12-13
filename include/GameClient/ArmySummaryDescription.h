#pragma once

#include <memory>

class INI;
struct FieldParse;
class ArmySummaryDescriptionConfig;
extern _STL::auto_ptr<ArmySummaryDescriptionConfig> TheArmySummaryDescriptionConfig;
extern const FieldParse ArmySummaryDescriptionFields[];
void parseArmySummaryDescriptionDefinition(INI *ini);

class ThingTemplate;

class Rva002206F9Sink
{
public:
	virtual void visit(const ThingTemplate *thingTemplate);
};

class Rva0037DCA5
{
public:
	const ThingTemplate *GetThingTemplate();
	int rva0037DF8D(Rva002206F9Sink *sink);

	char m_unk0x00[0x90];
	int m_templateCount;
};

class ArmySummaryDescription
{
public:
	bool rva002206F9(Rva0037DCA5 *unit);

	int m_unk0x00;
	Rva002206F9Sink m_sink;
	char m_unk0x08[0x18];
	int m_mode;
};
