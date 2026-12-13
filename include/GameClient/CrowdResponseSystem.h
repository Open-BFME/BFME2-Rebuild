#pragma once

#include <map>

class INI;
struct FieldParse;
extern const FieldParse CrowdResponseTemplateFieldParse[];

class CrowdResponseTemplate
{
public:
	int *getCrowdResponseDataForThreshold(int threshold);
	void parseFromINI(INI *ini);

private:
	int m_unknown0;
	int m_unknown4;
	std::map<int, int> m_dataByThreshold;
};
